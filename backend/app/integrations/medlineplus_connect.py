"""MedlinePlus Connect — clinical code to patient education.

Only codes explicitly supplied in the user query are used. No code mapping is
invented: if the query contains no supported clinical code, the provider is
reported as `not_configured` for that request.
"""
from __future__ import annotations

import hashlib
import re

from app.integrations.base import FetchError, http
from app.schemas.models import MedicalDocument, SourceStatus, SourceStatusEnum
from app.utils.text import truncate

NAME = "MedlinePlus Connect"
PROVIDER = "U.S. National Library of Medicine"
ENDPOINT = "https://connect.medlineplus.gov/service"
DOCS_URL = "https://medlineplus.gov/medlineplus-connect/web-service/"
ICD10CM_OID = "2.16.840.1.113883.6.90"
HEALTH_CHECK_CODE = "E11.9"  # documented ICD-10-CM code for type 2 diabetes
CODE_RE = re.compile(r"\b([A-TV-Z][0-9][0-9AB](?:\.[0-9A-Z]{1,4})?)\b", re.IGNORECASE)


def detect_code(query: str) -> str | None:
    match = CODE_RE.search(query)
    return match.group(1).upper() if match else None


def _strip_html(value: str) -> str:
    return " ".join(re.sub(r"<[^>]+>", " ", value or "").split())


async def lookup(code: str) -> list[MedicalDocument]:
    response = await http.get(
        ENDPOINT,
        params={
            "mainSearchCriteria.v.cs": ICD10CM_OID,
            "mainSearchCriteria.v.c": code,
            "informationRecipient.languageCode.c": "en",
            "knowledgeResponseType": "application/json",
        },
        cache_key=f"mplus-connect:{code}",
    )
    payload = response.json()
    entries = payload.get("feed", {}).get("entry", [])
    if isinstance(entries, dict):
        entries = [entries]
    documents: list[MedicalDocument] = []
    for entry in entries:
        title = entry.get("title", {}).get("_value") or f"MedlinePlus topic for {code}"
        link = ""
        for candidate in entry.get("link", []):
            if candidate.get("rel") == "alternate":
                link = candidate.get("href", "")
        summary = _strip_html(entry.get("summary", {}).get("_value", ""))
        documents.append(
            MedicalDocument(
                id="mpc-" + hashlib.sha1((code + title).encode()).hexdigest()[:10],
                source="MedlinePlus Connect",
                source_key="medlineplus_connect",
                kind="patient_education",
                title=title,
                summary=truncate(summary, 900) or f"Patient education linked to clinical code {code}.",
                url=link or None,
                metadata={"code": code, "code_system": "ICD-10-CM"},
            )
        )
    return documents


def skipped_status() -> SourceStatus:
    return SourceStatus(
        key="medlineplus_connect",
        name=NAME,
        provider=PROVIDER,
        status=SourceStatusEnum.NOT_CONFIGURED,
        detail="No supported clinical code in the query (e.g. E11.9); mapping is never guessed",
        documentation=DOCS_URL,
        purpose="Patient education mapped from a clinical code",
    )


async def health() -> SourceStatus:
    try:
        docs = await lookup(HEALTH_CHECK_CODE)
        return SourceStatus(
            key="medlineplus_connect",
            name=NAME,
            provider=PROVIDER,
            status=SourceStatusEnum.CONNECTED if docs else SourceStatusEnum.DEGRADED,
            detail=f"Responded for test code {HEALTH_CHECK_CODE}" if docs else "No entries returned",
            documents=len(docs),
            documentation=DOCS_URL,
            purpose="Patient education mapped from a clinical code",
        )
    except (FetchError, ValueError) as exc:
        return SourceStatus(
            key="medlineplus_connect",
            name=NAME,
            provider=PROVIDER,
            status=SourceStatusEnum.UNAVAILABLE,
            detail=str(exc),
            documentation=DOCS_URL,
            purpose="Patient education mapped from a clinical code",
        )
