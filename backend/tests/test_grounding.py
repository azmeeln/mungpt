"""Tests for citation support checking."""
from app.schemas.models import MedicalDocument
from app.services.grounding import verify_citations


def _doc(index: int, title: str, summary: str) -> MedicalDocument:
    return MedicalDocument(
        id=f"doc-{index}",
        source="Fixture",
        source_key="fixture",
        kind="health_topic",
        title=title,
        summary=summary,
        url=f"https://example.org/{index}",
    )


DOCS = [
    _doc(1, "Migraine", "Migraine causes throbbing headache with nausea and light sensitivity."),
    _doc(2, "Influenza", "Influenza causes fever, cough and muscle aches."),
]


def test_supported_citation_is_kept():
    answer = "Migraine typically causes a throbbing headache with nausea [1]."
    cleaned, report = verify_citations(answer, DOCS)
    assert "[1]" in cleaned
    assert report["citations"] == 1
    assert report["supported"] == 1
    assert report["support_rate"] == 1.0


def test_unsupported_citation_is_removed():
    answer = "Influenza is caused by a bacterial infection of the liver [2]."
    cleaned, report = verify_citations(answer, DOCS)
    assert "[2]" not in cleaned
    assert report["supported"] == 0
    assert report["unsupported_markers"] == ["[2]"]
    assert "Influenza is caused" in cleaned


def test_mixed_citations_keep_only_the_supported_marker():
    answer = "Fever and cough suggest influenza [2], while liver failure explains jaundice [1]."
    cleaned, report = verify_citations(answer, DOCS)
    assert "[2]" in cleaned
    assert "[1]" not in cleaned
    assert report["citations"] == 2
    assert report["supported"] == 1


def test_answer_without_citations_is_untouched():
    answer = "Speak to a doctor if symptoms persist."
    cleaned, report = verify_citations(answer, DOCS)
    assert cleaned == answer
    assert report["citations"] == 0
    assert report["support_rate"] is None


def test_missing_document_is_treated_as_unsupported():
    cleaned, report = verify_citations("Asthma causes wheezing [9].", DOCS)
    assert "[9]" not in cleaned
    assert report["unsupported_markers"] == ["[9]"]
