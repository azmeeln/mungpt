"""Text utilities shared by the safety engine and the three algorithms.

Kept dependency-light on purpose: the same normalisation rules must be applied
to user queries and retrieved documents, otherwise the comparison between
algorithms stops being fair.
"""
from __future__ import annotations

import re
import unicodedata

STOPWORDS: frozenset[str] = frozenset(
    """
    a about above after again against all am an and any are aren't as at be because been
    before being below between both but by can cannot could couldn't did didn't do does
    doesn't doing don't down during each few for from further had hadn't has hasn't have
    haven't having he her here hers herself him himself his how i i'm if in into is isn't
    it it's its itself just me more most my myself no nor not of off on once only or other
    ought our ours ourselves out over own same shan't she should shouldn't so some such than
    that that's the their theirs them themselves then there there's these they this those
    through to too under until up very was wasn't we were weren't what when where which
    while who whom why will with won't would wouldn't you your yours yourself yourselves
    also may might must shall please tell show give help feel feeling
    """.split()
)

NEGATORS: frozenset[str] = frozenset(
    """
    no not never without denies deny denied denying none dont don't doesnt doesn't didnt
    didn't isn't isnt aren't arent wasn't wasnt weren't werent unlikely
    """.split()
)

# Tokens that end a negation scope ("no fever but a cough").
CONTRAST: frozenset[str] = frozenset(
    {"but", "however", "although", "except", "yet", "then", "though", "just", "only"}
)

# Words that carry no retrieval value for medical API search.
QUERY_NOISE: frozenset[str] = STOPWORDS | frozenset(
    """
    doctor doctors hospital symptom symptoms pain hurts hurting hurt day days week weeks
    month months year years time sometimes really lot little bit today yesterday
    """.split()
)

_APOSTROPHE = re.compile(r"[\u2018\u2019]")
_NON_ALNUM = re.compile(r"[^a-z0-9\s\-]")
_WS = re.compile(r"\s+")


def normalise(text: str) -> str:
    """Lowercase, strip accents and collapse punctuation without losing words."""
    text = unicodedata.normalize("NFKD", text)
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    text = _APOSTROPHE.sub("'", text)
    text = text.replace("'", "").lower()
    text = _NON_ALNUM.sub(" ", text)
    return _WS.sub(" ", text).strip()


def tokenize(text: str) -> list[str]:
    return [tok for tok in normalise(text).split() if tok]


def content_tokens(text: str) -> list[str]:
    return [tok for tok in tokenize(text) if tok not in STOPWORDS and len(tok) > 1]


def stem(token: str) -> str:
    """Conservative suffix stripper (no external corpus dependency)."""
    for suffix in ("ingly", "edly", "ation", "ness", "ment", "ing", "ies", "ed", "es", "s"):
        if len(token) > len(suffix) + 3 and token.endswith(suffix):
            if suffix == "ies":
                return token[: -3] + "y"
            return token[: -len(suffix)]
    return token


def build_search_terms(query: str, max_terms: int = 4) -> list[str]:
    """Extract the medical search terms sent to the external APIs."""
    tokens = [tok for tok in content_tokens(query) if tok not in QUERY_NOISE]
    seen: set[str] = set()
    ordered: list[str] = []
    for tok in tokens:
        if tok not in seen:
            seen.add(tok)
            ordered.append(tok)
    return ordered[:max_terms]


def sentence_split(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+", text.strip())
    return [part.strip() for part in parts if len(part.strip()) > 25]


def truncate(text: str, limit: int = 900) -> str:
    text = " ".join(text.split())
    if len(text) <= limit:
        return text
    cut = text[:limit]
    last_stop = cut.rfind(". ")
    if last_stop > limit * 0.55:
        return cut[: last_stop + 1]
    return cut.rstrip(",;: ") + "…"


def negation_windows(tokens: list[str], window: int = 3) -> list[tuple[int, int]]:
    """Spans of tokens governed by a negator.

    Expansion stops at contrast words so "no fever but a cough" only negates fever.
    "cannot"/"can't" are intentionally not negators: "cannot breathe" is a finding.
    """
    spans: list[tuple[int, int]] = []
    for index, token in enumerate(tokens):
        if token not in NEGATORS:
            continue
        end = index + 1
        while end < len(tokens) and end <= index + window:
            if tokens[end] in CONTRAST:
                break
            end += 1
        spans.append((max(0, index - 2), end))
    return spans


def is_negated(tokens: list[str], position: int, spans: list[tuple[int, int]]) -> bool:
    return any(start <= position < end for start, end in spans)


_RESOLVED = frozenset(
    """
    gone resolved stopped better improving eased settled disappeared
    """.split()
)


def _is_resolved(tokens: list[str], end: int, window: int = 4) -> bool:
    """Treat "pain that has gone away" as a past symptom, not a current one."""
    for position in range(end, min(len(tokens), end + window)):
        if tokens[position] in _RESOLVED:
            return True
        if tokens[position] in {"away", "now", "already"}:
            continue
        if position > end and tokens[position] in NEGATORS:
            return True
    return False


def find_phrases(text: str, phrases: list[str]) -> list[str]:
    """Return phrase matches that are not negated in the surrounding context.

    Phrases that begin with a negator ("not breathing", "cannot breathe") describe
    the emergency itself, so the negation check must not swallow them.
    """
    normalised = normalise(text)
    tokens = normalised.split()
    spans = negation_windows(tokens)
    flat = " ".join(tokens)
    matches: list[str] = []
    for phrase in phrases:
        needle = normalise(phrase)
        start = flat.find(needle)
        if start == -1:
            continue
        token_index = len(flat[:start].split())
        self_negating = needle.split()[0] in NEGATORS
        if not self_negating and is_negated(tokens, min(token_index, len(tokens) - 1), spans):
            continue
        if _is_resolved(tokens, token_index + len(needle.split())):
            continue
        matches.append(phrase)
    return matches


def negated_phrases(text: str, phrases: list[str]) -> list[str]:
    normalised = normalise(text)
    tokens = normalised.split()
    spans = negation_windows(tokens)
    flat = " ".join(tokens)
    out: list[str] = []
    for phrase in phrases:
        needle = normalise(phrase)
        start = flat.find(needle)
        if start == -1:
            continue
        token_index = len(flat[:start].split())
        if is_negated(tokens, min(token_index, len(tokens) - 1), spans):
            out.append(phrase)
    return out


def extract_duration(text: str) -> str | None:
    normalised = normalise(text)
    match = re.search(
        r"\b(\d{1,3}|a|an|one|two|three|four|five|six|seven|several|few)\s+"
        r"(hour|hours|day|days|week|weeks|month|months|year|years)\b",
        normalised,
    )
    if match:
        return match.group(0)
    for phrase in ("since yesterday", "since this morning", "for a while", "all day"):
        if phrase in normalised:
            return phrase
    return None


def extract_severity(text: str) -> str | None:
    normalised = normalise(text)
    for severity in ("mild", "moderate", "severe", "unbearable", "worst ever", "excruciating"):
        if severity in normalised:
            return severity
    return None


def normalise_url(value: str | None) -> str | None:
    if not value:
        return None
    if value.startswith("http://") or value.startswith("https://"):
        return value
    return None
