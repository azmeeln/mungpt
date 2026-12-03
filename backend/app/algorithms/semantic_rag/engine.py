"""MunGPT Semantic: sentence embeddings + semantic search + Retrieval-Augmented Generation.

Embeddings come from a configurable sentence-transformer served through ONNX
(fastembed). Generation uses a configurable OpenAI-compatible LLM; when no key is
configured the chatbot degrades to retrieval-only summaries and says so plainly.
"""
from __future__ import annotations

import asyncio
import hashlib
import logging
import math
import re
import time
from threading import Lock

import httpx
import numpy as np
from fastembed import TextEmbedding

from app.core.config import settings
from app.schemas.models import (
    AlgorithmDetail,
    ChatRequest,
    ChatResponse,
    MedicalDocument,
    RankedDocument,
    SafetyAssessment,
    Urgency,
)
from app.safety.engine import combine_urgency
from app.services.retrieval import retrieve
from app.services.grounding import verify_citations
from app.utils.text import content_tokens, sentence_split, truncate

ALGORITHM_NAME = "Sentence Embeddings + RAG"
ALGORITHM_SHORT = "semantic"
logger = logging.getLogger("mungpt.semantic")

_model: TextEmbedding | None = None
_model_lock = Lock()

# Embedding text length is a trade-off: the title plus the opening sentences are
# usually enough to rank a page, but 320 characters cut most MedlinePlus topics off
# before their symptom section, so "symptoms of type 2 diabetes" ranked pages by
# their introduction only. 1,100 characters stays inside MiniLM's token window and
# costs a few hundred milliseconds on the free CPU host.
EMBED_CHAR_LIMIT = 600
_EMBED_CACHE_LIMIT = 3000
_embed_cache: dict[str, np.ndarray] = {}


def get_model() -> TextEmbedding:
    global _model
    if _model is None:
        with _model_lock:
            if _model is None:
                _model = TextEmbedding(model_name=settings.embedding_model)
    return _model


def _embed(texts: list[str]) -> np.ndarray:
    model = get_model()
    vectors = list(model.embed(texts, batch_size=8))
    matrix = np.vstack(vectors).astype(np.float32)
    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    return matrix / np.clip(norms, 1e-9, None)


def _cache_key(text: str) -> str:
    return hashlib.sha1(text.encode("utf-8")).hexdigest()


def _embed_cached(texts: list[str]) -> np.ndarray:
    """Embed only cache misses; returns a matrix aligned with ``texts``."""
    missing = [text for text in texts if _cache_key(text) not in _embed_cache]
    if missing:
        vectors = _embed(missing)
        for text, vector in zip(missing, vectors):
            if len(_embed_cache) >= _EMBED_CACHE_LIMIT:
                _embed_cache.pop(next(iter(_embed_cache)))
            _embed_cache[_cache_key(text)] = vector
    return np.vstack([_embed_cache[_cache_key(text)] for text in texts])


async def _embed_async(texts: list[str]) -> np.ndarray:
    return await asyncio.to_thread(_embed_cached, texts)


def _document_text(document: MedicalDocument) -> str:
    return truncate(f"{document.title}. {document.summary}", EMBED_CHAR_LIMIT)


def _rank(
    query_vector: np.ndarray, document_vectors: np.ndarray, documents: list[MedicalDocument]
) -> list[RankedDocument]:
    similarities = (document_vectors @ query_vector).ravel()
    order = np.argsort(similarities)[::-1]
    return [
        RankedDocument(
            document=documents[int(index)],
            score=round(float(similarities[index]), 4),
            rank=rank,
        )
        for rank, index in enumerate(order, start=1)
    ]


_BULLET_FIX = re.compile(r"(?<=[.;:!?])\s+[-\u2022*]\s+")


def _tidy_lists(text: str) -> str:
    """Put list items on their own lines.

    The renderer treats a line starting with "- " as a bullet, so a model that
    returns the whole list on one line ("... [1]. - Cystitis ... [3]. - Bladder
    cancer ...") collapses into a single paragraph. Splitting after sentence
    punctuation restores the structure without touching the wording.
    """
    if not text:
        return text
    text = re.sub(r"\n{3,}", "\n\n", text)
    # A bullet glyph always starts a new item, whatever precedes it.
    text = re.sub(r"[ \t]*\u2022[ \t]*", "\n- ", text)
    text = _BULLET_FIX.sub("\n- ", text)
    return text.lstrip("\n")


def _projection(
    query_vector: np.ndarray,
    document_vectors: np.ndarray,
    documents: list[MedicalDocument],
    ranked: list[RankedDocument],
    limit: int = 8,
) -> dict:
    """2-D PCA of the query and its top documents, for the embedding-space plot.

    This is computed from the vectors actually used for ranking, so the picture is
    evidence of what the model did, not an illustration of what it might do.
    """
    vectors = {document.id: document_vectors[index] for index, document in enumerate(documents)}
    top = [item for item in ranked[:limit] if item.document.id in vectors]
    if len(top) < 2:
        return {}

    matrix = np.vstack([query_vector, *[vectors[item.document.id] for item in top]])
    centered = matrix - matrix.mean(axis=0, keepdims=True)
    try:
        _, singular, vt = np.linalg.svd(centered, full_matrices=False)
    except np.linalg.LinAlgError:
        return {}
    if vt.shape[0] < 2:
        return {}

    coords = centered @ vt[:2].T
    scale = float(np.abs(coords).max()) or 1.0
    coords = coords / scale

    total = float((singular**2).sum()) or 1.0
    variance = [round(float(value**2 / total), 3) for value in singular[:2]]

    return {
        "query": {
            "label": "your query",
            "x": round(float(coords[0, 0]), 3),
            "y": round(float(coords[0, 1]), 3),
        },
        "documents": [
            {
                "id": item.document.id,
                "label": item.document.title[:52],
                "source": item.document.source,
                "x": round(float(coords[index + 1, 0]), 3),
                "y": round(float(coords[index + 1, 1]), 3),
                "rank": item.rank,
                "score": item.score,
            }
            for index, item in enumerate(top)
        ],
        "explained_variance": variance,
        "method": "PCA (SVD) on the 384-d vectors used for ranking",
    }


SYSTEM_PROMPT = (
    "You are MunGPT, an academic healthcare information assistant. Answer ONLY from the "
    "provided source context. Rules: never diagnose; never prescribe or give dosages; never "
    "tell a user to stop prescribed medication; cite sources inline as [1], [2]; if the context "
    "does not answer the question, say so. Keep the answer under 200 words, plain language, and "
    "end with one sentence reminding the user this is not medical advice. If you use bullet "
    "points, put each one on its own line."
)


def _passage(text: str, weights: dict[str, float], size: int = 1200) -> str:
    """Return the window of ``text`` that best covers the query, starting at it.

    MedlinePlus pages put "What are the symptoms…" two thirds of the way down, so
    truncating from the start hands the model the introduction and it correctly
    reports that the symptoms are missing. The window begins at the highest-scoring
    sentence and runs forward, because the answer continues below that sentence.
    """
    if not text:
        return text
    sentences = re.split(r"(?<=[.!?])\s+", text)
    # Score each sentence on its own, not on the whole window: every window that
    # reaches the symptom section contains it, so window-level scoring ties and the
    # first (introduction) window wins.
    scores = [
        sum(weight for term, weight in weights.items() if term in sentence.lower())
        + (0.6 if sentence.strip().endswith(("?", ":")) else 0.0)
        for sentence in sentences
    ]
    best_index = max(range(len(sentences)), key=lambda index: (scores[index], -index))
    return " ".join(sentences[best_index:])[:size]


def _context_block(ranked: list[RankedDocument], terms: list[str], limit: int = 5) -> str:
    documents = [item.document for item in ranked[:limit]]
    total = max(1, len(documents))
    # Weight terms by how rare they are across the retrieved set, so "symptoms"
    # outranks "diabetes" (which appears in every document and localises nothing).
    document_text = [f"{doc.title} {doc.summary}".lower() for doc in documents]
    weights = {
        term: math.log((total + 1) / (1 + sum(1 for text in document_text if term in text)))
        for term in set(terms)
    }
    blocks = [
        f"[{item.rank}] {item.document.title} ({item.document.source})\n"
        f"{_passage(item.document.summary, weights)}"
        for item in ranked[:limit]
    ]
    return "\n\n".join(blocks)


async def _call_llm(query: str, safety: SafetyAssessment, context: str) -> tuple[str | None, str]:
    if not settings.llm_configured:
        return None, "not_configured"

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {
            "role": "user",
            "content": (
                f"Safety classification from the MunGPT safety engine: {safety.urgency.value}.\n"
                f"Question: {query}\n\nSource context:\n{context}"
            ),
        },
    ]
    url = settings.llm_base_url.rstrip("/") + "/v1/chat/completions"
    payload = {
        "model": settings.llm_model,
        "messages": messages,
        "temperature": settings.llm_temperature,
        "max_tokens": settings.llm_max_tokens,
        "stream": False,
    }
    try:
        async with httpx.AsyncClient(timeout=settings.llm_timeout_s) as client:
            response = await client.post(
                url,
                json=payload,
                headers={"Authorization": f"Bearer {settings.llm_api_key}"},
            )
        if response.status_code >= 400:
            logger.warning("LLM rejected request: %s %s", response.status_code, response.text[:200])
            return None, f"llm_error_{response.status_code}"
        data = response.json()
        content = data["choices"][0]["message"]["content"].strip()
        if not content:
            return None, "llm_empty_response"
        return content, "generated"
    except (httpx.HTTPError, KeyError, IndexError, ValueError) as exc:
        logger.warning("LLM call failed: %s", exc)
        return None, "llm_unavailable"


def _fallback_text(ranked: list[RankedDocument], threshold: float) -> str:
    relevant = [item for item in ranked if item.score >= threshold][:3] or ranked[:2]
    if not relevant:
        return (
            "Semantic retrieval returned no documents for this query, so no grounded answer "
            "could be produced."
        )
    lines = [
        "**Generative summary is unavailable** — no LLM is configured (or the configured "
        "provider failed). These are retrieved source passages, not a generated answer.",
    ]
    for item in relevant:
        if item.document.kind == "literature":
            journal = item.document.metadata.get("journal") or "PubMed record"
            excerpt = f"{journal}. Literature citation retrieved for this query."
        else:
            sentences = sentence_split(item.document.summary)
            excerpt = " ".join(sentences[:2]) if sentences else item.document.summary
        lines.append(f"\n**{item.document.title}** [{item.rank}] · {item.document.source}")
        lines.append(truncate(excerpt, 420))
    lines.append(
        "\nSet `MUNGPT_LLM_API_KEY` to enable grounded generation. Semantic similarity measures "
        "meaning overlap, not the likelihood of any condition."
    )
    return "\n".join(lines)


async def respond(request: ChatRequest, safety: SafetyAssessment) -> ChatResponse:
    started = time.perf_counter()
    retrieval = await retrieve(request.query, request.limit)
    documents = retrieval.documents

    # Terminology stubs and bare record titles carry no context for an answer; they
    # only dilute the ranking and make the model describe what it cannot answer.
    substantive = [document for document in documents if len(document.summary) >= 120]
    if substantive:
        documents = substantive

    if not documents:
        return ChatResponse(
            chatbot_id="semantic",
            algorithm_name=ALGORITHM_NAME,
            algorithm_short=ALGORITHM_SHORT,
            user_query=request.query,
            response_text=(
                "No medical documents were retrieved from the configured APIs, so MunGPT "
                "Semantic has no context to ground an answer. Check the API Sources page for "
                "provider status."
            ),
            urgency_level=safety.urgency,
            safety_flags=safety.flags,
            processing_time_ms=int((time.perf_counter() - started) * 1000),
            api_latency_ms=retrieval.api_latency_ms,
            confidence_explanation="No retrieval context; semantic ranking was not possible.",
            safety_message=safety.message,
            safety_reasoning=safety.reasoning,
            source_statuses=retrieval.sources,
            generation_status="no_context",
            detail=AlgorithmDetail(
                preprocessing={
                    "embedding_model": settings.embedding_model,
                    "documents": 0,
                    "retrieval_terms": retrieval.terms,
                },
                notes=["Retrieval returned zero documents; no embedding or generation was run."],
            ),
        )

    query_vector = (await _embed_async([request.query]))[0]
    document_vectors = await _embed_async([_document_text(document) for document in documents])
    ranked = _rank(query_vector, document_vectors, documents)

    top_k = min(settings.semantic_top_k, len(ranked))
    selected = [item for item in ranked[:top_k] if item.score >= settings.semantic_threshold]
    if not selected:
        selected = ranked[: min(2, len(ranked))]

    context = _context_block(selected, content_tokens(request.query))
    generated, generation_status = await _call_llm(request.query, safety, context)
    grounding: dict = {"checked": False}
    if generated:
        # Verification re-joins sentences with spaces, so list formatting has to be
        # restored afterwards, not before.
        generated, grounding = verify_citations(generated, [item.document for item in selected])
        generated = _tidy_lists(generated)
        if not generated.strip():
            generated = None
            generation_status = "blocked_unsupported_citations"
    response_text = generated or _fallback_text(selected, settings.semantic_threshold)

    urgency = combine_urgency(safety.urgency, Urgency.NON_EMERGENCY)

    return ChatResponse(
        chatbot_id="semantic",
        algorithm_name=ALGORITHM_NAME,
        algorithm_short=ALGORITHM_SHORT,
        user_query=request.query,
        response_text=response_text,
        urgency_level=urgency,
        safety_flags=safety.flags,
        retrieved_sources=[item.document for item in selected],
        relevance_scores=[item.score for item in selected],
        processing_time_ms=int((time.perf_counter() - started) * 1000),
        api_latency_ms=retrieval.api_latency_ms,
        confidence_explanation=(
            f"Semantic similarity over {len(documents)} retrieved documents using "
            f"{settings.embedding_model}. Similarity measures meaning overlap; it does not "
            "establish clinical relevance, correctness or disease probability. "
            + (
                "The answer was generated by an LLM grounded in the retrieved context and may "
                "still contain unsupported statements."
                if generated
                else "No LLM was used, so the response is an extractive summary of retrieved text."
            )
        ),
        safety_message=safety.message,
        safety_reasoning=safety.reasoning,
        source_statuses=retrieval.sources,
        detail=AlgorithmDetail(
            preprocessing={
                "embedding_model": settings.embedding_model,
                "embedding_dimensions": int(query_vector.shape[0]),
                "documents_embedded": len(documents),
                "embed_char_limit": EMBED_CHAR_LIMIT,
                "embedding_cache_entries": len(_embed_cache),
                "projection": _projection(query_vector, document_vectors, documents, ranked),
                "top_k": top_k,
                "threshold": settings.semantic_threshold,
                "selected_context": [item.document.id for item in selected],
                "generation_status": generation_status,
                "llm_provider": settings.llm_provider if settings.llm_configured else None,
                "llm_model": settings.llm_model if settings.llm_configured else None,
                "temperature": settings.llm_temperature if settings.llm_configured else None,
                "grounding": grounding,
            },
            ranking=[item.model_copy(update={"rank": i + 1}) for i, item in enumerate(ranked[:6])],
            rules=[],
            retrieval_terms=retrieval.terms,
            notes=[
                "The embedding model is a general-purpose sentence transformer, not a medically validated model.",
                "Embeddings are computed per request over live retrieved documents.",
                "If generation is unavailable the response is clearly labelled as retrieval-only.",
            ],
        ),
        generated_by_llm=bool(generated),
        llm_provider=settings.llm_provider if generated else None,
        llm_model=settings.llm_model if generated else None,
        generation_status=generation_status,
    )
