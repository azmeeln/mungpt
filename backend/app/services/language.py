"""Query interpretation layer: language detection and normalisation to English.

Everything downstream — the safety lexicon, the rule base, the retrieval terms —
is written in English. A Malay query sent straight into that pipeline produces
nonsense: "saya sakit perut" used to survive tokenisation as a proper noun and
surface an author called Saya. This module converts the *input* while leaving
the user's own words untouched for display.

Order of work:
1. Detect the language with cheap heuristics (no model download).
2. Translate known Malay symptom phrases with a curated lexicon, preserving
   negation, which machine translation is prone to drop.
3. Fall back to the configured LLM for anything the lexicon cannot cover.

The result is cached: the same query is interpreted once per process.
"""
from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass, field

from app.core.config import settings
from app.utils.text import normalise

logger = logging.getLogger("mungpt.language")

# Malay / Indonesian symptom phrases mapped onto the English vocabulary the rule
# base and retrieval layer already understand. Longest phrases win.
MALAY_SYMPTOMS: dict[str, str] = {
    "sakit perut": "abdominal pain",
    "sakit kepala": "headache",
    "sakit dada": "chest pain",
    "sakit tekak": "sore throat",
    "sakit sendi": "joint pain",
    "sakit belakang": "back pain",
    "sakit otot": "muscle ache",
    "sakit telinga": "ear pain",
    "sakit mata": "itchy eyes",
    "sakit gigi": "toothache",
    "pedih ulu hati": "heartburn",
    "pedih kencing": "burning urination",
    "kerap kencing": "frequent urination",
    "susah tidur": "cannot sleep",
    "sukar tidur": "cannot sleep",
    "hilang selera makan": "loss of appetite",
    "hilang selera": "loss of appetite",
    "sesak nafas": "shortness of breath",
    "sukar bernafas": "shortness of breath",
    "sesak dada": "chest tightness",
    "hidung tersumbat": "blocked nose",
    "mata gatal": "itchy eyes",
    "bengkak kelenjar": "swollen glands",
    "berdebar-debar": "heart racing",
    "cirit-birit": "diarrhoea",
    "cirit birit": "diarrhoea",
    "demam": "fever",
    "batuk": "cough",
    "selsema": "runny nose",
    "loya": "nausea",
    "muntah": "vomiting",
    "sembelit": "constipation",
    "ruam": "rash",
    "gatal-gatal": "itching",
    "gatal": "itching",
    "bengkak": "joint swelling",
    "kebas": "numbness",
    "letih": "fatigue",
    "penat": "fatigue",
    "lemah": "fatigue",
    "pening": "dizziness",
    "pusing": "dizziness",
    "berpeluh": "sweating",
    "menggigil": "chills",
    "dahaga": "excessive thirst",
    "haus": "excessive thirst",
    "cemas": "anxiety",
    "risau": "anxiety",
    "murung": "depression",
    "sesak": "shortness of breath",
    "bernafas": "shortness of breath",
    "nafas": "shortness of breath",
    "gatal tekak": "sore throat",
    "sakit ulu hati": "heartburn",
    "nafas pendek": "shortness of breath",
}

# Words that carry no clinical meaning but break English tokenisation.
MALAY_FILLER: frozenset[str] = frozenset(
    """
    saya aku awak anda dia diaorang kami kita mereka ini itu yang dan atau tetapi tapi
    dengan untuk pada dari sejak sudah telah akan masih juga sangat amat sedikit banyak
    ada tak tidak tiada bukan tanpa sebab kerana oleh dalam luar atas bawah dekat
    berasa rasa mengalami sejak selama kali sangat
    """.split()
)

NEGATORS_MS: frozenset[str] = frozenset(
    {"tidak", "tak", "tiada", "bukan", "tanpa", "takde", "xde", "belum", "takda"}
)

MALAY_MARKERS: frozenset[str] = frozenset(
    """
    saya aku awak anda dia kami kita mereka ini itu yang dan atau tetapi tapi dengan
    untuk pada dari sudah telah akan masih juga sangat sakit demam batuk muntah loya
    pening sesak nafas perut kepala dada tekak sendi
    berapa harga rumah apa bila mana siapa kenapa bagaimana tolong tulis cerita
    """.split()
)

# Phrases whose Malay negation means "unable to", not "does not have". Translating
# them as negated symptoms would invert the clinical meaning.
CANNOT_PHRASES: dict[str, str] = {
    "tidak boleh bernafas": "difficulty breathing",
    "tak boleh bernafas": "difficulty breathing",
    "tak dapat bernafas": "difficulty breathing",
    "tidak dapat bernafas": "difficulty breathing",
    "susah bernafas": "difficulty breathing",
}

NUMBER_WORDS: dict[str, str] = {
    "satu": "1", "dua": "2", "tiga": "3", "empat": "4", "lima": "5",
    "enam": "6", "tujuh": "7", "lapan": "8", "sembilan": "9", "sepuluh": "10",
}

# Vocabulary that marks a question as belonging to this system's domain. Used to
# refuse general-purpose questions instead of returning medical sources that only
# happen to share a word.
MEDICAL_TERMS: frozenset[str] = frozenset(
    """
    symptom symptoms pain ache aching hurt fever cough cold flu influenza sore throat
    breath breathing breathe breathless wheeze wheezing chest heart cardiac palpitation dizzy
    dizziness faint fainted collapse collapsed unconscious seizure stroke headache
    migraine nausea vomit vomiting diarrhoea diarrhea constipation stomach abdominal
    belly cramp reflux heartburn ulcer urine urinary bladder kidney pee urinate
    burning rash itch itchy skin hives allergy allergic swelling swollen joint knee
    back spine muscle tired fatigue sleep insomnia anxious anxiety panic depressed
    depression mood stress weight appetite thirst hungry sugar glucose diabetes
    insulin blood pressure hypertension hypo hyper thyroid asthma copd pneumonia
    tuberculosis dengue malaria typhoid jaundice liver hepatitis infection virus
    bacteria antibiotic medicine medication drug drugs dose dosage side effect
    prescription tablet tablets vitamin supplement pregnancy pregnant period
    menstruation bleeding blood wound injury burn fracture sprain tooth dental gum
    eye eyes vision sight ear hearing nose sinus throat tonsil gland lymph node
    numbness numb tingling weakness tremble trembling sweat sweating chills shiver
    vomiting dehydration dizzy emergency ambulance hospital clinic doctor nurse
    medical health healthcare disease condition diagnosis treatment therapy cure
    """.split()
)

TIME_WORDS: dict[str, str] = {
    "hari": "days", "minggu": "weeks", "bulan": "months", "tahun": "years", "jam": "hours",
}

ENGLISH_MARKERS: frozenset[str] = frozenset(
    """
    i me my the a an and or but with for since have has had feel feeling pain hurt
    hurts ache aching fever cough sore throat chest breath breathing dizzy nausea
    vomiting rash itch joint back headache tired cannot not no without days weeks
    """.split()
)

_NON_LATIN = re.compile(
    r"[\u0590-\u05FF\u0600-\u06FF\u0750-\u077F"          # Hebrew, Arabic
    r"\u0900-\u097F\u0980-\u09FF\u0A00-\u0AFF"          # Devanagari, Bengali, Gurmukhi/Gujarati
    r"\u0B80-\u0BFF\u0C00-\u0C7F\u0C80-\u0CFF\u0D00-\u0D7F"  # Tamil, Telugu, Kannada, Malayalam
    r"\u0E00-\u0E7F\u3040-\u30FF\u4E00-\u9FFF\uAC00-\uD7AF]"  # Thai, Kana, Han, Hangul
)


@dataclass(frozen=True)
class Interpretation:
    original: str
    language: str          # en | ms | other
    english: str
    symptoms: tuple[str, ...] = field(default_factory=tuple)
    negated: tuple[str, ...] = field(default_factory=tuple)
    method: str = "passthrough"   # passthrough | lexicon | llm | lexicon+llm
    translated: bool = False

    def as_dict(self) -> dict:
        return {
            "language": self.language,
            "method": self.method,
            "translated": self.translated,
            "english": self.english,
            "symptoms_detected": list(self.symptoms),
            "symptoms_negated": list(self.negated),
        }


_cache: dict[str, Interpretation] = {}
_CACHE_LIMIT = 512


def detect_language(text: str) -> str:
    if _NON_LATIN.search(text):
        return "other"
    tokens = normalise(text).split()
    if not tokens:
        return "en"
    malay = sum(1 for token in tokens if token in MALAY_MARKERS)
    english = sum(1 for token in tokens if token in ENGLISH_MARKERS)
    if malay and malay >= max(1, english * 0.75):
        return "ms"
    return "en"


def _phrase_matches(text: str) -> list[tuple[int, int, str, str]]:
    """Longest-first phrase matches over the normalised text, as (start, end, phrase, english)."""
    flat = " ".join(normalise(text).split())
    matches: list[tuple[int, int, str, str]] = []
    taken: list[tuple[int, int]] = []
    for phrase in sorted(MALAY_SYMPTOMS, key=lambda item: len(item.split()), reverse=True):
        needle = " ".join(normalise(phrase).split())
        if not needle:
            continue
        start = flat.find(needle)
        while start != -1:
            end = start + len(needle)
            if not any(start < used_end and end > used_start for used_start, used_end in taken):
                matches.append((start, end, phrase, MALAY_SYMPTOMS[phrase]))
                taken.append((start, end))
                break
            start = flat.find(needle, end)
    return sorted(matches)


def _is_negated_ms(tokens: list[str], index: int, window: int = 3) -> bool:
    """Negation in Malay, stopping at contrast words so 'tiada demam tapi batuk'
    negates only the fever."""
    contrast = {"tapi", "tetapi", "namun", "cuma", "melainkan", "sebaliknya"}
    for position in range(index - 1, max(-1, index - window - 1), -1):
        if tokens[position] in contrast:
            return False
        if tokens[position] in NEGATORS_MS:
            return True
    return False


def _normalise_duration(text: str) -> str:
    """Turn 'tiga hari' into '3 days' so the retrieval layer sees a usable duration."""
    tokens = text.split()
    out: list[str] = []
    index = 0
    while index < len(tokens):
        current = tokens[index]
        nxt = tokens[index + 1] if index + 1 < len(tokens) else ""
        if current in NUMBER_WORDS and nxt in TIME_WORDS:
            out.append(f"{NUMBER_WORDS[current]} {TIME_WORDS[nxt]}")
            index += 2
            continue
        if current in TIME_WORDS and out and out[-1].isdigit():
            out.append(TIME_WORDS[current])
            index += 1
            continue
        out.append(current)
        index += 1
    return " ".join(out)


def _apply_lexicon(text: str) -> tuple[str, list[str], list[str], bool]:
    flat = " ".join(normalise(text).split())
    present: list[str] = []
    negated: list[str] = []

    # "cannot breathe" expresses a symptom, so it is resolved before negation runs.
    for phrase, english in sorted(CANNOT_PHRASES.items(), key=lambda pair: len(pair[0].split()), reverse=True):
        needle = " ".join(normalise(phrase).split())
        if needle and needle in flat:
            if english not in present:
                present.append(english)
            flat = re.sub(r"\b" + re.escape(needle) + r"\b", " ", flat)

    matches = _phrase_matches(flat)
    if not matches and not present:
        return "", [], [], False

    tokens = flat.split()
    segments: list[str] = []
    cursor = 0
    for start, end, _phrase, english in matches:
        segments.append(flat[cursor:start])
        token_index = len(flat[:start].split())
        if _is_negated_ms(tokens, token_index):
            negated.append(english)
        elif english not in present:
            present.append(english)
        cursor = end
    segments.append(flat[cursor:])

    leftovers = [
        token for token in " ".join(segments).split()
        if token not in MALAY_FILLER and token not in NEGATORS_MS and len(token) > 1
    ]
    english = " ".join(
        [*[f"no {term}" for term in negated], *present, *_normalise_duration(" ".join(leftovers)).split()]
    )
    return re.sub(r"\s+", " ", english).strip(), present, negated, True


def _llm_interpret(text: str) -> tuple[str, list[str], list[str]] | None:
    """Ask the configured LLM to translate and tag the query. Returns None on failure."""
    if not settings.llm_configured:
        return None
    prompt = (
        "You convert patient symptom descriptions into English medical search input.\n"
        "Return STRICT JSON with keys: language (ISO 639-1), english (string), "
        "symptoms (array of short English medical terms), negated (array of terms the patient denies).\n"
        "Rules: never invent symptoms, never diagnose, keep numbers and durations, "
        "preserve 'no'/'not' meaning. Output JSON only.\n\n"
        f"Text: {text}"
    )
    try:
        import httpx

        url = settings.llm_base_url.rstrip("/") + "/v1/chat/completions"
        payload = {
            "model": settings.llm_model,
            "messages": [
                {"role": "system", "content": "You are a careful medical translation component. Output JSON only."},
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.0,
            "max_tokens": 220,
        }
        with httpx.Client(timeout=20.0) as client:
            response = client.post(
                url,
                headers={"Authorization": f"Bearer {settings.llm_api_key}", "Content-Type": "application/json"},
                json=payload,
            )
        if response.status_code >= 400:
            logger.warning("LLM interpretation rejected: %s", response.status_code)
            return None
        content = response.json()["choices"][0]["message"]["content"]
        content = content.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
        data = json.loads(content)
        english = str(data.get("english") or "").strip()
        if not english:
            return None
        symptoms = [str(item) for item in data.get("symptoms") or []]
        negated = [str(item) for item in data.get("negated") or []]
        return english, symptoms, negated
    except Exception as exc:  # noqa: BLE001 - interpretation must never break a request
        logger.warning("LLM interpretation failed: %s", exc)
        return None


def interpret(text: str) -> Interpretation:
    """Return the English working form of a query, its language and its symptoms."""
    key = text.strip().lower()
    cached = _cache.get(key)
    if cached is not None:
        return cached

    language = detect_language(text)
    if language == "en":
        result = Interpretation(original=text, language="en", english=text)
        _remember(key, result)
        return result

    english, symptoms, negated, matched = _apply_lexicon(text)
    method = "lexicon" if matched else "none"

    # Without a recognised symptom the lexicon has nothing reliable to say, so the
    # LLM gets one shot at it. With symptoms already extracted the call is skipped:
    # the curated mapping is deterministic and the latency is better spent elsewhere.
    if not symptoms and settings.llm_configured:
        llm_result = _llm_interpret(text)
        if llm_result:
            llm_english, llm_symptoms, llm_negated = llm_result
            english = llm_english
            symptoms = list(dict.fromkeys([*symptoms, *llm_symptoms]))
            negated = list(dict.fromkeys([*negated, *llm_negated]))
            method = "lexicon+llm" if matched else "llm"

    if not english.strip():
        # Nothing recognisable: hand the original text downstream and let the
        # relevance gate decide whether anything is worth answering with.
        english = text.strip()

    result = Interpretation(
        original=text,
        language=language,
        english=english,
        symptoms=tuple(dict.fromkeys(symptoms)),
        negated=tuple(dict.fromkeys(negated)),
        method=method,
        translated=True,
    )
    _remember(key, result)
    return result


def _remember(key: str, value: Interpretation) -> None:
    if len(_cache) >= _CACHE_LIMIT:
        _cache.pop(next(iter(_cache)))
    _cache[key] = value


def reset_cache() -> None:
    _cache.clear()


def is_medical_query(interpretation: Interpretation) -> bool:
    """True when the interpreted query is about health at all.

    Symptom matches settle it immediately. Otherwise the English form is scanned
    for medical vocabulary; a question with none is out of scope for MunGPT and
    should be refused rather than answered with an unrelated source.
    """
    if interpretation.symptoms or interpretation.negated:
        return True
    tokens = set(normalise(interpretation.english).split())
    return bool(tokens & MEDICAL_TERMS)
