"""HTTP API surface for MunGPT."""
from __future__ import annotations

import asyncio
import logging
import os
import time
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, Query

from app.core.config import settings
from app.database import store
from app.integrations.base import cache
from app.schemas.models import (
    ChatRequest,
    ChatResponse,
    ChatbotId,
    CompareResponse,
    EvaluationSummary,
    HealthResponse,
    JudgmentRequest,
    SourceHealthResponse,
)
from app.safety import engine as safety_engine
from app.services import chat_service, retrieval

logger = logging.getLogger("mungpt.api")
router = APIRouter(prefix="/api")
STARTED_AT = datetime.now(timezone.utc).isoformat(timespec="seconds")


@router.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    return HealthResponse(
        status="ok",
        version=settings.version,
        environment=settings.environment,
        timestamp=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        llm_configured=settings.llm_configured,
        embedding_model=settings.embedding_model,
        database="sqlite",
        started_at=STARTED_AT,
        pid=os.getpid(),
    )


@router.get("/config")
async def config() -> dict:
    return settings.public_config()


@router.post("/chat/{chatbot_id}", response_model=ChatResponse)
async def chat(chatbot_id: ChatbotId, request: ChatRequest) -> ChatResponse:
    try:
        return await chat_service.run_chat(chatbot_id, request)
    except Exception as exc:  # noqa: BLE001
        logger.exception("chat failed for %s", chatbot_id)
        raise HTTPException(
            status_code=502,
            detail=f"{chat_service.ALGORITHM_LABELS.get(chatbot_id, chatbot_id)} could not complete the request: {exc}",
        ) from exc


@router.post("/compare", response_model=CompareResponse)
async def compare(request: ChatRequest) -> CompareResponse:
    try:
        return await chat_service.run_comparison(request)
    except Exception as exc:  # noqa: BLE001
        logger.exception("comparison failed")
        raise HTTPException(status_code=502, detail=f"Comparison failed: {exc}") from exc


@router.post("/safety/assess")
async def assess_safety(request: ChatRequest) -> dict:
    assessment = safety_engine.assess(request.query)
    return assessment.model_dump()


@router.get("/sources")
async def sources() -> dict:
    statuses = await retrieval.check_health()
    overall = "operational"
    if any(status.status.value == "unavailable" for status in statuses):
        overall = "degraded"
    if all(status.status.value == "unavailable" for status in statuses):
        overall = "outage"
    return {
        "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "overall": overall,
        "sources": [status.model_dump() for status in statuses],
        "cache": cache.stats(),
    }


@router.get("/sources/health", response_model=SourceHealthResponse)
async def source_health() -> SourceHealthResponse:
    statuses = await retrieval.check_health()
    overall = "operational"
    if any(status.status.value == "unavailable" for status in statuses):
        overall = "degraded"
    return SourceHealthResponse(
        checked_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        sources=statuses,
        overall=overall,
    )


@router.get("/evaluation/summary", response_model=EvaluationSummary)
async def evaluation_summary() -> EvaluationSummary:
    return EvaluationSummary(**store.summary())


@router.get("/evaluation/interactions")
async def interactions(limit: int = Query(default=30, ge=1, le=200), chatbot_id: str | None = None):
    return {"interactions": store.recent_interactions(limit=limit, chatbot_id=chatbot_id)}


@router.post("/evaluation/judgments")
async def create_judgment(request: JudgmentRequest) -> dict:
    try:
        judgment_id = store.add_judgment(
            request.interaction_id,
            request.relevant_document_ids,
            request.graded_relevance,
            request.evaluator,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {"judgment_id": judgment_id, "status": "recorded"}


@router.delete("/evaluation")
async def clear_evaluation() -> dict:
    if not settings.allow_data_reset:
        raise HTTPException(
            status_code=403,
            detail=(
                "Evaluation data reset is disabled on this deployment. Set "
                "MUNGPT_ALLOW_DATA_RESET=true on the server to enable it."
            ),
        )
    store.clear()
    return {"status": "cleared"}


@router.post("/evaluation/benchmark")
async def benchmark(payload: dict) -> dict:
    """Run a small, explicit query set through all three chatbots.

    Results are real executions recorded in the evaluation store; nothing is
    simulated. Kept to 5 queries to bound external API usage.
    """
    queries = payload.get("queries") or []
    if not isinstance(queries, list) or not queries:
        raise HTTPException(status_code=422, detail="Provide 1-5 queries")
    queries = [str(query)[:300] for query in queries[:5]]

    runs = []
    for query in queries:
        started = time.perf_counter()
        comparison = await chat_service.run_comparison(ChatRequest(query=query))
        runs.append(
            {
                "query": query,
                "wall_time_ms": int((time.perf_counter() - started) * 1000),
                "results": [
                    {
                        "chatbot_id": result.chatbot_id,
                        "processing_time_ms": result.processing_time_ms,
                        "api_latency_ms": result.api_latency_ms,
                        "retrieved_documents": len(result.retrieved_sources),
                        "urgency": result.urgency_level.value,
                        "interaction_id": result.interaction_id,
                    }
                    for result in comparison.results
                ],
            }
        )
        await asyncio.sleep(0.4)
    return {"queries_run": len(runs), "runs": runs}
