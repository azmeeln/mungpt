"""openFDA — drug labels and reported adverse events.

Two rules are enforced in code and in the response text:
  * adverse event reports do not establish causation;
  * labels are returned as retrieved text, never as prescribing advice.
"""
from __future__ import annotations

import asyncio
import hashlib

from app.core.config import settings
from app.integrations.base import FetchError, http
from app.schemas.models import MedicalDocument, SourceStatus, SourceStatusEnum
from app.utils.text import truncate

NAME = "openFDA"
PROVIDER = "U.S. Food and Drug Administration"
LABEL_ENDPOINT = "https://api.fda.gov/drug/label.json"
EVENT_ENDPOINT = "https://api.fda.gov/drug/event.json"
DOCS_URL = "https://open.fda.gov/apis/"


def _auth_params() -> dict[str, str]:
    return {"api_key": settings.openfda_key} if settings.openfda_key else {}


def _doc_id(prefix: str, value: str) -> str:
    return prefix + hashlib.sha1(value.encode()).hexdigest()[:10]


def _first(value) -> str:
    if isinstance(value, list) and value:
        return str(value[0])
    return ""


async def _labels(term: str, limit: int) -> list[MedicalDocument]:
    search = f'openfda.generic_name:"{term}" OR openfda.brand_name:"{term}"'
    response = await http.get(
        LABEL_ENDPOINT,
        params={"search": search, "limit": max(1, min(limit, 5)), **_auth_params()},
        cache_key=f"fda-label:{term}:{limit}",
    )
    payload = response.json()
    documents: list[MedicalDocument] = []
    for result in payload.get("results", []):
        openfda = result.get("openfda", {})
        brand = _first(openfda.get("brand_name"))
        generic = _first(openfda.get("generic_name"))
        title = f"{brand or generic} — drug label" if (brand or generic) else f"Drug label: {term}"
        parts = []
        for field in ("indications_and_usage", "warnings", "adverse_reactions", "drug_interactions"):
            text = _first(result.get(field))
            if text:
                parts.append(f"{field.replace('_', ' ').title()}: {truncate(text, 420)}")
        if not parts:
            continue
        set_id = _first(result.get("set_id"))
        url = (
            f"https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid={set_id}"
            if set_id
            else f"{LABEL_ENDPOINT}?search={search}"
        )
        documents.append(
            MedicalDocument(
                id=_doc_id("fda-", set_id or title),
                source="openFDA (Drug Label)",
                source_key="openfda",
                kind="drug_label",
                title=title,
                summary=truncate(" ".join(parts), 1000),
                url=url,
                metadata={"generic_name": generic, "brand_name": brand, "set_id": set_id},
            )
        )
    return documents


async def _events(term: str) -> list[MedicalDocument]:
    search = f'patient.drug.medicinalproduct:"{term}"'
    response = await http.get(
        EVENT_ENDPOINT,
        params={
            "search": search,
            "count": "patient.reaction.reactionmeddrapt.exact",
            "limit": 5,
            **_auth_params(),
        },
        cache_key=f"fda-event-count:{term}",
    )
    payload = response.json()
    reactions = payload.get("results", [])
    if not reactions:
        return []
    total_response = await http.get(
        EVENT_ENDPOINT,
        params={"search": search, "limit": 1, **_auth_params()},
        cache_key=f"fda-event-total:{term}",
    )
    total = total_response.json().get("meta", {}).get("results")
    top = ", ".join(f"{item['term'].lower()} ({item['count']})" for item in reactions[:5])
    summary = (
        f"openFDA received {total} adverse event reports mentioning this medicinal product. "
        f"Most frequently reported reaction terms: {top}. "
        "Reports are voluntary and do not establish that the product caused the reaction."
    )
    return [
        MedicalDocument(
            id=_doc_id("fda-ev-", term),
            source="openFDA (Adverse Events)",
            source_key="openfda",
            kind="adverse_event",
            title=f"Reported adverse events mentioning {term}",
            summary=truncate(summary, 700),
            url=f"{EVENT_ENDPOINT}?search={search}",
            metadata={"reports": total, "reaction_terms": [r["term"] for r in reactions]},
        )
    ]


async def search(terms: list[str], limit: int, *, drug_term: str | None = None) -> list[MedicalDocument]:
    if not drug_term:
        return []
    results = await asyncio.gather(
        _labels(drug_term, limit), _events(drug_term), return_exceptions=True
    )
    documents: list[MedicalDocument] = []
    for result in results:
        if isinstance(result, list):
            documents.extend(result)
        elif isinstance(result, FetchError) and result.status_code == 404:
            continue  # openFDA returns 404 when no records match
        elif isinstance(result, Exception):
            raise result
    return documents


async def health() -> SourceStatus:
    try:
        response = await http.get(
            LABEL_ENDPOINT,
            params={"search": 'openfda.generic_name:"metformin"', "limit": 1, **_auth_params()},
            cache_key="fda-health",
        )
        ok = response.status_code == 200
        return SourceStatus(
            key="openfda",
            name=NAME,
            provider=PROVIDER,
            status=SourceStatusEnum.CONNECTED if ok else SourceStatusEnum.DEGRADED,
            detail=f"Drug label endpoint responded {response.status_code}",
            documents=1 if ok else 0,
            documentation=DOCS_URL,
            purpose="Drug labels, safety information and reported adverse events",
        )
    except FetchError as exc:
        return SourceStatus(
            key="openfda",
            name=NAME,
            provider=PROVIDER,
            status=SourceStatusEnum.UNAVAILABLE,
            detail=str(exc),
            documentation=DOCS_URL,
            purpose="Drug labels, safety information and reported adverse events",
        )
