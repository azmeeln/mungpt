"""Citation support checking.

A generated sentence that carries [3] is making a claim about what document 3
says. This module checks that claim against the document text and removes
markers that the source does not support, so an answer cannot borrow authority
from a citation it never earned.
"""
from __future__ import annotations

import re

from app.schemas.models import MedicalDocument
from app.utils.text import content_tokens, stem

CITATION_RE = re.compile(r"\[(\d+)\]")
_SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+|;\s+|,\s+(?=while\b|whereas\b|but\b)")


def _token_set(text: str) -> set[str]:
    return {stem(token) for token in content_tokens(text) if len(token) > 3}


def verify_citations(
    answer: str, documents: list[MedicalDocument], minimum_coverage: float = 0.5
) -> tuple[str, dict]:
    """Return the answer with unsupported citation markers removed, plus a report.

    A claim is supported when at least half of its content words appear in the
    cited document. A single shared word is not enough: "influenza is caused by a
    bacterial liver infection" shares only the disease name with a page about
    influenza symptoms, and that must not count as evidence.
    """
    if not answer or not documents:
        return answer, {"citations": 0, "supported": 0, "support_rate": None, "unsupported_markers": []}

    document_tokens = [_token_set(f"{doc.title} {doc.summary}") for doc in documents]
    total = 0
    supported = 0
    unsupported: list[str] = []
    kept_sentences: list[str] = []

    for sentence in _SENTENCE_SPLIT.split(answer.strip()):
        markers = [int(value) for value in CITATION_RE.findall(sentence)]
        if not markers:
            kept_sentences.append(sentence)
            continue

        sentence_tokens = _token_set(sentence)
        supported_ids: list[int] = []
        for marker in markers:
            total += 1
            if not 0 < marker <= len(documents) or not sentence_tokens:
                unsupported.append(f"[{marker}]")
                continue
            overlap = sentence_tokens & document_tokens[marker - 1]
            coverage = len(overlap) / len(sentence_tokens)
            if len(overlap) >= 2 and coverage >= minimum_coverage:
                supported += 1
                supported_ids.append(marker)
            else:
                unsupported.append(f"[{marker}]")

        if len(supported_ids) != len(markers):
            sentence = CITATION_RE.sub(
                lambda match: match.group(0) if int(match.group(1)) in supported_ids else "",
                sentence,
            )
            sentence = re.sub(r"\s{2,}", " ", sentence).replace(" .", ".").strip()
        kept_sentences.append(sentence)

    cleaned = " ".join(kept_sentences).strip()
    report = {
        "citations": total,
        "supported": supported,
        "support_rate": round(supported / total, 3) if total else None,
        "unsupported_markers": unsupported,
        "checked": True,
    }
    return cleaned, report
