"""Orchestration: safety engine → retrieval → algorithm → evaluation record."""
from __future__ import annotations

import asyncio
import logging
import time

from app.algorithms.rule_based import engine as rule_based
from app.algorithms.semantic_rag import engine as semantic
from app.algorithms.tfidf import engine as tfidf
from app.database import store
from app.safety import engine as safety_engine
from app.schemas.models import (
    AlgorithmDetail,
    ChatRequest,
    ChatResponse,
    ChatbotId,
    CompareResponse,
    SafetyAssessment,
    Urgency,
)
from app.services import language

logger = logging.getLogger("mungpt.chat")

ENGINES = {
    "rule_based": rule_based.respond,
    "nlp": tfidf.respond,
    "semantic": semantic.respond,
}

ALGORITHM_LABELS = {
    "rule_based": "Rule-Based Expert System",
    "nlp": "TF-IDF + Cosine Similarity",
    "semantic": "Sentence Embeddings + RAG",
}

_URGENCY_RANK = {
    Urgency.INSUFFICIENT_INFORMATION: 0,
    Urgency.NON_EMERGENCY: 1,
    Urgency.URGENT: 2,
    Urgency.EMERGENCY: 3,
}


def _merge_safety(*assessments: SafetyAssessment | None) -> SafetyAssessment | None:
    """Union of two assessments: highest urgency wins, flags are combined.

    The original text and its English interpretation are both screened so a red
    flag expressed in Malay cannot slip through because the lexicon is English.
    """
    present = [item for item in assessments if item is not None]
    if not present:
        return None
    strongest = max(present, key=lambda item: (_URGENCY_RANK[item.urgency], len(item.flags)))
    flags = {flag.rule_id: flag for item in present for flag in item.flags}
    reasoning: list[str] = []
    for item in present:
        for line in item.reasoning:
            if line not in reasoning:
                reasoning.append(line)
    negated = list(dict.fromkeys(term for item in present for term in item.negated_terms))
    return SafetyAssessment(
        urgency=strongest.urgency,
        escalated=any(item.escalated for item in present),
        flags=list(flags.values()),
        reasoning=reasoning,
        message=strongest.message,
        negated_terms=negated,
    )


def _record(response: ChatResponse) -> None:
    try:
        interaction_id = store.record_interaction(
            chatbot_id=response.chatbot_id,
            query=response.user_query,
            urgency=response.urgency_level.value,
            processing_time_ms=response.processing_time_ms,
            api_latency_ms=response.api_latency_ms,
            document_ids=[doc.id for doc in response.retrieved_sources],
            scores=response.relevance_scores,
            safety_flags=len(response.safety_flags),
            llm_used=response.generated_by_llm,
        )
        response.interaction_id = interaction_id
    except Exception as exc:  # noqa: BLE001 - evaluation must never break a chat reply
        logger.warning("failed to record interaction: %s", exc)


def _out_of_scope(chatbot_id: ChatbotId, request: ChatRequest, interpretation, started: float) -> ChatResponse:
    """Refuse a question the system is not built to answer.

    Returning an unrelated MedlinePlus page because one word overlapped is worse
    than saying no: it looks authoritative and teaches the user nothing.
    """
    malay = interpretation.language == "ms"
    text = (
        "MunGPT hanya menjawab soalan berkaitan kesihatan dan simptom. Sila terangkan "
        "simptom yang anda alami, contohnya \"saya sakit perut sejak dua hari\"."
        if malay
        else "MunGPT answers health and symptom questions only. Describe what you are "
        "feeling — for example \"I have had a sore throat and fever for two days\" — "
        "and I will look it up in the medical sources."
    )
    elapsed = int((time.perf_counter() - started) * 1000)
    return ChatResponse(
        chatbot_id=chatbot_id,
        algorithm_name=ALGORITHM_LABELS[chatbot_id],
        algorithm_short=chatbot_id,
        user_query=request.query,
        response_text=text,
        urgency_level=Urgency.NON_EMERGENCY,
        processing_time_ms=elapsed,
        api_latency_ms=0,
        confidence_explanation=(
            "No medical content was detected in the interpreted query, so no sources "
            "were retrieved and no answer was generated."
        ),
        detail=AlgorithmDetail(
            preprocessing={**interpretation.as_dict(), "out_of_scope": True},
            notes=["Request refused before retrieval: the query is outside the health domain."],
        ),
        generation_status="out_of_scope",
    )


def _unsupported_language(chatbot_id: ChatbotId, request: ChatRequest, interpretation, started: float) -> ChatResponse:
    """Explain a language limitation instead of pretending the query was off-topic.

    A Chinese symptom description is a health question; saying "I only answer
    health questions" would be both wrong and unhelpful. Without a translation
    path the honest answer is which languages this build understands.
    """
    text = (
        "This build of MunGPT understands English and Malay only. Please describe your "
        "symptoms in either language — for example \"I have had a fever and cough for "
        "three days\" or \"saya demam dan batuk sejak tiga hari\".\n\n"
        "Versi MunGPT ini hanya memahami Bahasa Inggeris dan Bahasa Melayu. Sila tulis "
        "simptom anda dalam salah satu bahasa tersebut."
    )
    elapsed = int((time.perf_counter() - started) * 1000)
    return ChatResponse(
        chatbot_id=chatbot_id,
        algorithm_name=ALGORITHM_LABELS[chatbot_id],
        algorithm_short=chatbot_id,
        user_query=request.query,
        response_text=text,
        urgency_level=Urgency.NON_EMERGENCY,
        processing_time_ms=elapsed,
        api_latency_ms=0,
        confidence_explanation=(
            "The query uses a script this deployment cannot translate, so no retrieval or "
            "generation was performed."
        ),
        detail=AlgorithmDetail(
            preprocessing={**interpretation.as_dict(), "out_of_scope": True, "unsupported_language": True},
            notes=["No translation path was available for the detected script."],
        ),
        generation_status="unsupported_language",
    )


async def run_chat(chatbot_id: ChatbotId, request: ChatRequest) -> ChatResponse:
    if chatbot_id not in ENGINES:
        raise ValueError(f"unknown chatbot '{chatbot_id}'")

    started = time.perf_counter()
    interpretation = language.interpret(request.query)

    if interpretation.language == "other" and interpretation.method == "none":
        response = _unsupported_language(chatbot_id, request, interpretation, started)
        _record(response)
        return response

    # Safety is evaluated before scope: "my lips are blue and i cant breathe" contains
    # no dictionary symptom, and answering "I only cover health questions" to a
    # cyanotic patient is worse than answering nothing.
    safety = safety_engine.assess(request.query)

    if not language.is_medical_query(interpretation) and safety.urgency is not Urgency.EMERGENCY:
        response = _out_of_scope(chatbot_id, request, interpretation, started)
        _record(response)
        return response

    working_query = interpretation.english.strip() or request.query
    working_request = request
    if working_query != request.query:
        working_request = request.model_copy(update={"query": working_query})

    if working_search := (working_query if working_query != request.query else ""):
        safety = _merge_safety(safety, safety_engine.assess(working_search)) or safety

    response = await ENGINES[chatbot_id](working_request, safety)
    # The user always sees their own words, not the English working form.
    response.user_query = request.query
    # Safety engine always wins on urgency, whatever the algorithm decided.
    response.urgency_level = safety_engine.combine_urgency(safety.urgency, response.urgency_level)
    response.safety_flags = safety.flags
    response.safety_message = safety.message
    response.safety_reasoning = safety.reasoning
    if response.detail is not None:
        response.detail.preprocessing.update(interpretation.as_dict())
    _record(response)
    return response


async def run_comparison(request: ChatRequest) -> CompareResponse:
    started = time.perf_counter()
    results = await asyncio.gather(
        *(run_chat(chatbot, request) for chatbot in ENGINES),
        return_exceptions=False,
    )
    wall_ms = int((time.perf_counter() - started) * 1000)
    results = list(results)

    urgencies = {result.urgency_level.value for result in results}
    doc_counts = [len(result.retrieved_sources) for result in results]
    comparison = {
        "wall_time_ms": wall_ms,
        "fastest_algorithm": min(results, key=lambda r: r.processing_time_ms).chatbot_id,
        "most_documents": max(results, key=lambda r: len(r.retrieved_sources)).chatbot_id,
        "safety_agreement": len(urgencies) == 1,
        "urgency_variants": sorted(urgencies),
        "document_count_spread": max(doc_counts) - min(doc_counts) if doc_counts else 0,
        "notes": [
            "All three chatbots received the same query and the same retrieval layer.",
            "Processing time is measured per algorithm after the shared safety assessment.",
            "Retrieved document counts differ because each algorithm selects its own top-k.",
        ],
    }
    return CompareResponse(query=request.query, results=results, comparison=comparison)
