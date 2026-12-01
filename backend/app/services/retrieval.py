"""Shared retrieval layer used by all three algorithms.

Fair comparison depends on every chatbot seeing the same document pool, so the
fan-out, deduplication and normalisation live here and nowhere else.
"""
from __future__ import annotations

import asyncio
import time
from datetime import datetime, timezone

from app.core.config import settings
from app.integrations import clinical_tables, medlineplus, medlineplus_connect, ncbi, openfda
from app.integrations.base import FetchError, cache, timed_ms
from app.schemas.models import (
    MedicalDocument,
    RetrievalResult,
    SourceStatus,
    SourceStatusEnum,
)
from app.utils.text import build_search_terms, content_tokens, normalise

# Vocabulary used only to decide whether a query mentions a drug (openFDA lookup).
DRUG_HINTS = {
    "ibuprofen", "paracetamol", "acetaminophen", "aspirin", "metformin", "insulin",
    "amoxicillin", "penicillin", "antibiotic", "antibiotics", "statin", "atorvastatin",
    "omeprazole", "losartan", "amlodipine", "prednisolone", "prednisone", "salbutamol",
    "albuterol", "warfarin", "ibuprofen", "naproxen", "cetirizine", "loratadine",
    "sertraline", "fluoxetine", "levothyroxine", "hydroxychloroquine", "morphine",
    "tramadol", "codeine", "methotrexate", "doxycycline", "azithromycin", "vaccine",
}


def detect_drug_term(query: str) -> str | None:
    tokens = content_tokens(query)
    for token in tokens:
        if token in DRUG_HINTS or token.endswith("cillin") or token.endswith("mycin"):
            return token
    return None


def _document_key(document: MedicalDocument) -> str:
    return f"{document.source_key}:{normalise(document.title)[:70]}"


def deduplicate(documents: list[MedicalDocument]) -> list[MedicalDocument]:
    seen: set[str] = set()
    unique: list[MedicalDocument] = []
    for document in documents:
        key = _document_key(document)
        if key in seen:
            continue
        seen.add(key)
        unique.append(document)
    return unique


async def retrieve(query: str, limit: int | None = None) -> RetrievalResult:
    """Public entry point with single-flight coalescing.

    A comparison sends the same query to three algorithms simultaneously. Without
    coalescing they would each hit the providers and contend for the same sockets,
    which would distort the latency comparison. One in-flight retrieval is shared;
    every caller still receives its own copy and does its own ranking.
    """
    key = f"{query.strip().lower()}|{limit or settings.retrieval_limit}"
    task = _inflight.get(key)
    if task is None:
        task = asyncio.create_task(_retrieve(query, limit))
        _inflight[key] = task
        task.add_done_callback(lambda _task, k=key: _inflight.pop(k, None))
    result = await task
    return result.model_copy(deep=True)


_inflight: dict[str, asyncio.Task] = {}


async def _retrieve(query: str, limit: int | None = None) -> RetrievalResult:
    limit = limit or settings.retrieval_limit
    terms = build_search_terms(query)
    drug_term = detect_drug_term(query)
    started = time.perf_counter()

    tasks = {
        "medlineplus": medlineplus.search(terms, 12),
        "clinical_tables": clinical_tables.search(terms, max(3, limit // 2)),
        "openfda": openfda.search(terms, 3, drug_term=drug_term),
        "ncbi": ncbi.search(terms, max(3, limit // 2)),
    }

    results = await asyncio.gather(*tasks.values(), return_exceptions=True)
    documents: list[MedicalDocument] = []
    statuses: dict[str, SourceStatus] = {}
    errors: list[str] = []

    for key, outcome in zip(tasks.keys(), results):
        status = SOURCE_META[key]
        if isinstance(outcome, Exception):
            errors.append(f"{key}: {outcome}")
            statuses[key] = status.model_copy(
                update={
                    "status": SourceStatusEnum.UNAVAILABLE,
                    "detail": str(outcome)[:160],
                }
            )
            continue
        documents.extend(outcome)
        statuses[key] = status.model_copy(
            update={
                "status": SourceStatusEnum.CONNECTED if outcome else SourceStatusEnum.DEGRADED,
                "detail": f"{len(outcome)} document(s) retrieved" if outcome else "No documents for this query",
                "documents": len(outcome),
            }
        )

    code = medlineplus_connect.detect_code(query)
    if code:
        try:
            connect_docs = await medlineplus_connect.lookup(code)
            documents.extend(connect_docs)
            statuses["medlineplus_connect"] = SOURCE_META["medlineplus_connect"].model_copy(
                update={
                    "status": SourceStatusEnum.CONNECTED if connect_docs else SourceStatusEnum.DEGRADED,
                    "detail": f"{len(connect_docs)} patient-education entr(ies) for code {code}",
                    "documents": len(connect_docs),
                }
            )
        except Exception as exc:  # noqa: BLE001 - degraded, never fabricated
            errors.append(f"medlineplus_connect: {exc}")
            statuses["medlineplus_connect"] = SOURCE_META["medlineplus_connect"].model_copy(
                update={"status": SourceStatusEnum.UNAVAILABLE, "detail": str(exc)[:160]}
            )
    else:
        statuses["medlineplus_connect"] = medlineplus_connect.skipped_status()

    documents = deduplicate(documents)
    order = list(SOURCE_META.keys())
    ordered_statuses = [statuses[key] for key in order if key in statuses]
    unavailable = sum(1 for s in ordered_statuses if s.status == SourceStatusEnum.UNAVAILABLE)

    return RetrievalResult(
        query=query,
        terms=terms,
        documents=documents,
        sources=ordered_statuses,
        api_latency_ms=timed_ms(started),
        degraded=unavailable > 0 or not documents,
        errors=errors,
    )


SOURCE_META: dict[str, SourceStatus] = {
    "medlineplus": SourceStatus(
        key="medlineplus",
        name=medlineplus.NAME,
        provider=medlineplus.PROVIDER,
        status=SourceStatusEnum.CONNECTED,
        detail="",
        documentation=medlineplus.DOCS_URL,
        endpoint=medlineplus.ENDPOINT,
        purpose="Health topics, patient education and condition overviews",
    ),
    "clinical_tables": SourceStatus(
        key="clinical_tables",
        name=clinical_tables.NAME,
        provider=clinical_tables.PROVIDER,
        status=SourceStatusEnum.CONNECTED,
        detail="",
        documentation=clinical_tables.DOCS_URL,
        endpoint=clinical_tables.ENDPOINT,
        purpose="Condition terminology, synonyms and medical naming",
    ),
    "openfda": SourceStatus(
        key="openfda",
        name=openfda.NAME,
        provider=openfda.PROVIDER,
        status=SourceStatusEnum.CONNECTED,
        detail="",
        documentation=openfda.DOCS_URL,
        endpoint=openfda.LABEL_ENDPOINT,
        purpose="Drug labels, safety information and reported adverse events",
    ),
    "ncbi": SourceStatus(
        key="ncbi",
        name=ncbi.NAME,
        provider=ncbi.PROVIDER,
        status=SourceStatusEnum.CONNECTED,
        detail="",
        documentation=ncbi.DOCS_URL,
        endpoint=f"{ncbi.BASE}/esearch.fcgi",
        purpose="Medical literature and publication metadata",
    ),
    "medlineplus_connect": SourceStatus(
        key="medlineplus_connect",
        name=medlineplus_connect.NAME,
        provider=medlineplus_connect.PROVIDER,
        status=SourceStatusEnum.NOT_CONFIGURED,
        detail="",
        documentation=medlineplus_connect.DOCS_URL,
        endpoint=medlineplus_connect.ENDPOINT,
        purpose="Patient education mapped from a clinical code",
    ),
}


async def check_health() -> list[SourceStatus]:
    checks = await asyncio.gather(
        medlineplus.health(),
        clinical_tables.health(),
        openfda.health(),
        ncbi.health(),
        medlineplus_connect.health(),
        return_exceptions=True,
    )
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    statuses: list[SourceStatus] = []
    for key, outcome in zip(SOURCE_META.keys(), checks):
        meta = SOURCE_META[key]
        if isinstance(outcome, Exception):
            status = meta.model_copy(
                update={"status": SourceStatusEnum.UNAVAILABLE, "detail": str(outcome)[:160]}
            )
        else:
            status = outcome.model_copy(
                update={
                    "last_success": now,
                    "endpoint": meta.endpoint,
                    "documentation": meta.documentation or outcome.documentation,
                    "purpose": meta.purpose or outcome.purpose,
                    "name": meta.name,
                    "provider": meta.provider,
                }
            )
        statuses.append(status)
    return statuses


def cache_stats() -> dict:
    return cache.stats()
