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
from app.schemas.models import ChatRequest, ChatResponse, ChatbotId, CompareResponse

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


async def run_chat(chatbot_id: ChatbotId, request: ChatRequest) -> ChatResponse:
    if chatbot_id not in ENGINES:
        raise ValueError(f"unknown chatbot '{chatbot_id}'")
    safety = safety_engine.assess(request.query)
    response = await ENGINES[chatbot_id](request, safety)
    # Safety engine always wins on urgency, whatever the algorithm decided.
    response.urgency_level = safety_engine.combine_urgency(safety.urgency, response.urgency_level)
    response.safety_flags = safety.flags
    response.safety_message = safety.message
    response.safety_reasoning = safety.reasoning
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
