"""NCBI E-utilities / PubMed — medical literature metadata."""
from __future__ import annotations

import asyncio
import hashlib

from app.core.config import settings
from app.integrations.base import FetchError, http
from app.schemas.models import MedicalDocument, SourceStatus, SourceStatusEnum

NAME = "PubMed / NCBI E-utilities"
PROVIDER = "U.S. National Center for Biotechnology Information"
BASE = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
DOCS_URL = "https://www.ncbi.nlm.nih.gov/books/NBK25501/"


def _auth_params() -> dict[str, str]:
    params = {"db": "pubmed", "retmode": "json"}
    if settings.ncbi_email:
        params["email"] = settings.ncbi_email
    if settings.ncbi_key:
        params["api_key"] = settings.ncbi_key
    return params


async def search(terms: list[str], limit: int) -> list[MedicalDocument]:
    if not terms:
        return []
    term = " AND ".join(terms[:3])
    esearch = await http.get(
        f"{BASE}/esearch.fcgi",
        params={**_auth_params(), "term": term, "retmax": max(1, min(limit, 8)), "sort": "relevance"},
        cache_key=f"ncbi-es:{term}:{limit}",
    )
    ids = esearch.json().get("esearchresult", {}).get("idlist", [])
    if not ids:
        # AND is precise but often empty for symptom queries; widen once with OR.
        wide = " OR ".join(terms[:3])
        esearch = await http.get(
            f"{BASE}/esearch.fcgi",
            params={**_auth_params(), "term": wide, "retmax": max(1, min(limit, 8)), "sort": "relevance"},
            cache_key=f"ncbi-es-or:{wide}:{limit}",
        )
        ids = esearch.json().get("esearchresult", {}).get("idlist", [])
    if not ids:
        return []

    esummary = await http.get(
        f"{BASE}/esummary.fcgi",
        params={**_auth_params(), "id": ",".join(ids)},
        cache_key=f"ncbi-sum:{','.join(ids)}",
    )
    result = esummary.json().get("result", {})
    documents: list[MedicalDocument] = []
    for pmid in ids:
        record = result.get(pmid)
        if not record:
            continue
        title = (record.get("title") or "").rstrip(".")
        authors = ", ".join(a.get("name", "") for a in record.get("authors", [])[:2])
        journal = record.get("fulljournalname") or record.get("source") or ""
        documents.append(
            MedicalDocument(
                id="pmid-" + hashlib.sha1(pmid.encode()).hexdigest()[:10],
                source="PubMed",
                source_key="ncbi",
                kind="literature",
                title=title,
                summary=(
                    f"{authors + '. ' if authors else ''}{journal} "
                    f"({record.get('pubdate', 'date unknown')}). PubMed record {pmid}."
                ),
                url=f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/",
                metadata={"pmid": pmid, "journal": journal, "pubdate": record.get("pubdate")},
            )
        )
    return documents


async def health() -> SourceStatus:
    try:
        docs = await search(["hypertension"], 2)
        return SourceStatus(
            key="ncbi",
            name=NAME,
            provider=PROVIDER,
            status=SourceStatusEnum.CONNECTED if docs else SourceStatusEnum.DEGRADED,
            detail="PubMed search and summary responded" if docs else "No PubMed records returned",
            documents=len(docs),
            documentation=DOCS_URL,
            purpose="Medical literature and publication metadata",
        )
    except (FetchError, ValueError, asyncio.TimeoutError) as exc:
        return SourceStatus(
            key="ncbi",
            name=NAME,
            provider=PROVIDER,
            status=SourceStatusEnum.UNAVAILABLE,
            detail=str(exc),
            documentation=DOCS_URL,
            purpose="Medical literature and publication metadata",
        )
