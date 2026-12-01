"""Rule-based expert system tests (no network: retrieval is not exercised here)."""
from app.algorithms.rule_based.engine import (
    CLUSTERS,
    _rank_documents,
    extract_symptoms,
)
from app.schemas.models import MedicalDocument


def test_symptom_extraction_matches_concepts():
    present, _ = extract_symptoms("I have a cough, sore throat and a mild fever")
    assert {"cough", "sore_throat", "fever"}.issubset(present.keys())


def test_negation_excludes_symptom():
    present, denied = extract_symptoms("no fever and no cough, just a headache")
    assert "fever" not in present
    assert "cough" not in present
    assert "headache" in present
    assert "fever" in denied


def test_negation_window_respects_sentence_distance():
    present, _ = extract_symptoms("I have no fever but I do have a cough")
    assert "cough" in present


def test_clusters_reference_existing_symptoms():
    from app.algorithms.rule_based.engine import SYMPTOM_INDEX

    for cluster in CLUSTERS:
        for key in cluster.required + cluster.supporting:
            assert key in SYMPTOM_INDEX, f"{cluster.rule_id} references unknown symptom {key}"


def _doc(title: str, summary: str, kind: str = "health_topic") -> MedicalDocument:
    return MedicalDocument(
        id=title.lower().replace(" ", "-"),
        source="Fixture",
        source_key="fixture",
        kind=kind,
        title=title,
        summary=summary,
        url=None,
    )


def test_ranking_prefers_matching_topic():
    documents = [
        _doc("Cold and Cough Medicines", "Medicines for cough and cold symptoms."),
        _doc("Common Cold", "The common cold causes cough, sore throat and runny nose."),
        _doc("Diabetes Type 2", "Blood glucose is too high."),
    ]
    ranked = _rank_documents(
        documents,
        ["cough", "sore", "throat", "cold"],
        topics=("common cold",),
    )
    assert ranked[0].document.title == "Common Cold"
    assert ranked[0].score > ranked[-1].score


def test_ranking_handles_empty_corpus():
    assert _rank_documents([], ["cough"]) == []
