"""TF-IDF algorithm tests using synthetic documents (software testing only)."""
from app.algorithms.tfidf.engine import _preprocess, _rank
from app.schemas.models import MedicalDocument


def _doc(id_: str, title: str, summary: str) -> MedicalDocument:
    return MedicalDocument(
        id=id_, source="Fixture", source_key="fixture", kind="health_topic",
        title=title, summary=summary, url=None,
    )


DOCS = [
    _doc("a", "Asthma", "Asthma is a chronic lung disease that affects the airways and causes wheezing."),
    _doc("b", "Type 2 diabetes", "Diabetes affects how the body regulates blood glucose and insulin."),
    _doc("c", "Migraine", "Migraine causes throbbing headache with nausea and light sensitivity."),
]


def test_preprocess_removes_stopwords_and_stems():
    processed = _preprocess("I have been having headaches and nausea")
    assert "have" not in processed.split()
    assert "headach" in processed.split() or "headache" in processed.split()


def test_ranking_orders_by_cosine_similarity():
    ranked, diagnostics, _ = _rank("asthma wheezing airways", DOCS)
    assert ranked[0].document.title == "Asthma"
    assert ranked[0].score > 0
    assert diagnostics["corpus_size"] == 3
    assert diagnostics["feature_count"] > 0


def test_out_of_vocabulary_terms_are_reported():
    ranked, diagnostics, _ = _rank("xylophonic syndrome", DOCS)
    assert diagnostics["out_of_vocabulary_terms"]
    assert ranked[0].score < 0.2


def test_ranking_without_documents():
    ranked, diagnostics, _ = _rank("anything", [])
    assert ranked == []
    assert diagnostics["corpus_size"] == 0
