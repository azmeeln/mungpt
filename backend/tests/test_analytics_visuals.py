"""Tests for the two analytics visuals: evidence overlap and embedding projection."""
import numpy as np
import pytest

from app.algorithms.semantic_rag import engine as semantic
from app.database import store
from app.schemas.models import MedicalDocument, RankedDocument


def _record(chatbot_id: str, query: str, doc_ids: list[str]) -> None:
    store.record_interaction(
        chatbot_id=chatbot_id,
        query=query,
        urgency="routine",
        processing_time_ms=120,
        api_latency_ms=60,
        document_ids=doc_ids,
        scores=[0.5] * len(doc_ids),
        safety_flags=0,
        llm_used=False,
    )


@pytest.fixture()
def fresh_db(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "_db_path", tmp_path / "test.db")
    store.init_db()
    store.clear()
    yield
    store.clear()


def test_overlap_only_counts_queries_shared_by_two_algorithms(fresh_db):
    _record("rule_based", "same question", ["a", "b"])
    _record("nlp", "same question", ["b", "c"])
    _record("semantic", "a different question", ["a"])

    overlap = store.summary()["overlap"]

    assert overlap["comparable_queries"] == 1
    assert len(overlap["pairs"]) == 1
    pair = overlap["pairs"][0]
    assert (pair["a"], pair["b"]) == ("nlp", "rule_based")
    assert pair["jaccard"] == round(1 / 3, 3)
    assert pair["samples"] == 1
    assert overlap["strongest_pair"]["jaccard"] == pair["jaccard"]


def test_overlap_is_disjoint_when_no_documents_are_shared(fresh_db):
    _record("rule_based", "q", ["a"])
    _record("semantic", "q", ["b"])
    pair = store.summary()["overlap"]["pairs"][0]
    assert pair["jaccard"] == 0.0


def _doc(index: int) -> MedicalDocument:
    return MedicalDocument(
        id=f"doc-{index}",
        source="Fixture",
        source_key="fixture",
        kind="health_topic",
        title=f"Document {index}",
        summary="Synthetic vector for a geometry test.",
        url=f"https://example.org/{index}",
    )


def _projection(dimensions: int = 8, docs: int = 4, seed: int = 7) -> dict:
    rng = np.random.default_rng(seed)
    documents = [_doc(i) for i in range(docs)]
    vectors = rng.normal(size=(docs, dimensions))
    query_vector = rng.normal(size=dimensions)
    ranked = [
        RankedDocument(document=document, score=1 - index / docs, rank=index + 1)
        for index, document in enumerate(documents)
    ]
    return semantic._projection(query_vector, vectors, documents, ranked)


def test_projection_places_query_and_documents_inside_the_unit_box():
    projection = _projection()

    assert projection["query"]["label"] == "your query"
    assert len(projection["documents"]) == 4
    coords = [projection["query"], *projection["documents"]]
    assert all(-1.0 <= point["x"] <= 1.0 for point in coords)
    assert all(-1.0 <= point["y"] <= 1.0 for point in coords)
    assert max(abs(point["x"]) for point in coords) == pytest.approx(1.0)
    assert [item["rank"] for item in projection["documents"]] == [1, 2, 3, 4]
    assert 0 < sum(projection["explained_variance"]) <= 1.0


def test_projection_is_empty_when_there_is_nothing_to_project():
    assert semantic._projection(np.zeros(8), np.zeros((1, 8)), [_doc(0)], [
        RankedDocument(document=_doc(0), score=1.0, rank=1)
    ]) == {}
