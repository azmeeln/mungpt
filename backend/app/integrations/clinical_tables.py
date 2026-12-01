"""NLM Clinical Tables — Conditions value set (terminology lookup)."""
from __future__ import annotations

import hashlib
from urllib.parse import quote

from app.integrations.base import FetchError, http
from app.schemas.models import MedicalDocument, SourceStatus, SourceStatusEnum

NAME = "NLM Clinical Tables (Conditions)"
PROVIDER = "U.S. National Library of Medicine"
ENDPOINT = "https://clinicaltables.nlm.nih.gov/api/conditions/v3/search"
DOCS_URL = "https://clinicaltables.nlm.nih.gov/apidoc/conditions/v3/doc.html"


def _doc_id(name: str) -> str:
    return "ct-" + hashlib.sha1(name.encode()).hexdigest()[:10]


async def search(terms: list[str], limit: int) -> list[MedicalDocument]:
    if not terms:
        return []
    term = terms[0]
    response = await http.get(
        ENDPOINT,
        params={"terms": term, "maxList": limit},
        cache_key=f"ct:{term}:{limit}",
    )
    payload = response.json()
    if not isinstance(payload, list) or len(payload) < 4:
        raise FetchError("Unexpected Clinical Tables payload")

    names = [entry[0] for entry in payload[3] if entry and entry[0]]
    documents: list[MedicalDocument] = []
    for name in names:
        documents.append(
            MedicalDocument(
                id=_doc_id(name),
                source="NLM Clinical Tables",
                source_key="clinical_tables",
                kind="condition",
                title=name,
                summary=(
                    f"Condition terminology match for \u201c{term}\u201d in the NLM Clinical "
                    "Tables conditions value set. Terminology matching is not a diagnosis."
                ),
                url=f"{ENDPOINT}?terms={quote(term)}&maxList={limit}",
                metadata={"vocabulary": "NLM conditions value set", "search_term": term},
            )
        )
    return documents


async def health() -> SourceStatus:
    try:
        docs = await search(["asthma"], 3)
        return SourceStatus(
            key="clinical_tables",
            name=NAME,
            provider=PROVIDER,
            status=SourceStatusEnum.CONNECTED if docs else SourceStatusEnum.DEGRADED,
            detail="Terminology search responded" if docs else "No terminology matches returned",
            documents=len(docs),
            documentation=DOCS_URL,
            purpose="Condition terminology, synonyms and medical naming",
        )
    except (FetchError, ValueError) as exc:
        return SourceStatus(
            key="clinical_tables",
            name=NAME,
            provider=PROVIDER,
            status=SourceStatusEnum.UNAVAILABLE,
            detail=str(exc),
            documentation=DOCS_URL,
            purpose="Condition terminology, synonyms and medical naming",
        )
