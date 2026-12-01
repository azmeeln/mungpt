"""MedlinePlus Web Service (NLM) — health topics and patient education."""
from __future__ import annotations

import asyncio
import hashlib
import re

from lxml import etree

from app.integrations.base import FetchError, http
from app.schemas.models import MedicalDocument, SourceStatus, SourceStatusEnum

NAME = "MedlinePlus Health Topics"
PROVIDER = "U.S. National Library of Medicine / NIH"
ENDPOINT = "https://wsearch.nlm.nih.gov/ws/query"
DOCS_URL = "https://medlineplus.gov/about/developers/webservices/"
TAGS = re.compile(r"<[^>]+>")


def _clean(value: str | None) -> str:
    if not value:
        return ""
    return " ".join(TAGS.sub(" ", value).replace("&nbsp;", " ").split())


def _doc_id(url: str) -> str:
    return "mlp-" + hashlib.sha1(url.encode()).hexdigest()[:10]


async def search(terms: list[str], limit: int) -> list[MedicalDocument]:
    """MedlinePlus matches single health topics far better than joined phrases,
    so each distinct term is queried separately and the results merged."""
    if not terms:
        return []
    queries = terms[:3]
    per_term = max(2, limit // max(1, len(queries)))
    batches = await asyncio.gather(
        *(_search_one(term, per_term) for term in queries), return_exceptions=True
    )
    documents: list[MedicalDocument] = []
    error: Exception | None = None
    for outcome in batches:
        if isinstance(outcome, Exception):
            error = outcome
            continue
        documents.extend(outcome)
    if not documents and error is not None:
        raise error
    return documents


async def _search_one(term: str, limit: int) -> list[MedicalDocument]:
    response = await http.get(
        ENDPOINT,
        params={"db": "healthTopics", "term": term, "retmax": limit},
        cache_key=f"mlp:{term}:{limit}",
        accept="application/xml",
    )
    try:
        root = etree.fromstring(response.content)
    except etree.XMLSyntaxError as exc:  # pragma: no cover - defensive
        raise FetchError(f"Unparseable MedlinePlus response: {exc}") from exc

    documents: list[MedicalDocument] = []
    for node in root.findall(".//document"):
        url = node.get("url") or ""
        title = ""
        summary = ""
        organisation = ""
        for content in node.findall("content"):
            name = content.get("name")
            if name == "title":
                title = _clean(content.text)
            elif name in {"FullSummary", "snippet"} and not summary:
                summary = _clean(content.text)
            elif name == "organizationName":
                organisation = _clean(content.text)
        if not title or not url:
            continue
        documents.append(
            MedicalDocument(
                id=_doc_id(url),
                source="MedlinePlus",
                source_key="medlineplus",
                kind="health_topic",
                title=title,
                summary=summary or title,
                url=url,
                metadata={"provider": organisation or PROVIDER, "search_term": term},
            )
        )
    return documents


async def health() -> SourceStatus:
    try:
        docs = await search(["diabetes"], 1)
        ok = bool(docs)
        return SourceStatus(
            key="medlineplus",
            name=NAME,
            provider=PROVIDER,
            status=SourceStatusEnum.CONNECTED if ok else SourceStatusEnum.DEGRADED,
            detail="Health topic search responded" if ok else "Endpoint responded without documents",
            documents=len(docs),
            documentation=DOCS_URL,
            purpose="Health topics, patient education and condition overviews",
        )
    except FetchError as exc:
        return SourceStatus(
            key="medlineplus",
            name=NAME,
            provider=PROVIDER,
            status=SourceStatusEnum.UNAVAILABLE,
            detail=str(exc),
            documentation=DOCS_URL,
            purpose="Health topics, patient education and condition overviews",
        )
