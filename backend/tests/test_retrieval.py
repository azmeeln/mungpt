"""Retrieval-layer unit tests (pure functions, no network)."""
from app.schemas.models import MedicalDocument
from app.services.retrieval import deduplicate, detect_drug_term
from app.utils.text import build_search_terms, negated_phrases, find_phrases


def _doc(id_: str, title: str) -> MedicalDocument:
    return MedicalDocument(
        id=id_, source="Fixture", source_key="fixture", kind="health_topic",
        title=title, summary="summary", url=None,
    )


def test_deduplicate_keeps_first_document():
    docs = [_doc("1", "Asthma"), _doc("2", "Asthma"), _doc("3", "Diabetes")]
    unique = deduplicate(docs)
    assert [doc.id for doc in unique] == ["1", "3"]


def test_detect_drug_term_recognises_generic_names():
    assert detect_drug_term("is metformin safe with kidney disease") == "metformin"
    assert detect_drug_term("I have a headache") is None


def test_search_terms_drop_noise_words():
    terms = build_search_terms("I have had a sore throat and fever for three days")
    assert "sore" in terms and "throat" in terms
    assert "have" not in terms and "days" not in terms


def test_phrase_negation_helpers():
    text = "no chest pain but severe headache"
    assert find_phrases(text, ["chest pain"]) == []
    assert negated_phrases(text, ["chest pain"]) == ["chest pain"]
    assert find_phrases(text, ["severe headache"]) == ["severe headache"]
