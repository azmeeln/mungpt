"""API contract tests. External retrieval is stubbed so the suite is deterministic."""
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.schemas.models import MedicalDocument, RetrievalResult, SourceStatus, SourceStatusEnum
from app.schemas.models import utc_now

client = TestClient(app)


def _fixture_retrieval(query: str, limit: int | None = None) -> RetrievalResult:
    documents = [
        MedicalDocument(
            id="fixture-asthma",
            source="Fixture",
            source_key="fixture",
            kind="health_topic",
            title="Asthma",
            summary="Asthma is a chronic lung disease that causes wheezing and breathlessness.",
            url="https://example.org/asthma",
        ),
        MedicalDocument(
            id="fixture-cold",
            source="Fixture",
            source_key="fixture",
            kind="health_topic",
            title="Common Cold",
            summary="The common cold causes cough, sore throat and a runny nose.",
            url="https://example.org/cold",
        ),
    ]
    return RetrievalResult(
        query=query,
        terms=["asthma"],
        documents=documents,
        sources=[
            SourceStatus(
                key="fixture",
                name="Fixture",
                provider="test",
                status=SourceStatusEnum.CONNECTED,
                detail="2 documents",
                documents=2,
            )
        ],
        api_latency_ms=12,
        degraded=False,
    )


@pytest.fixture(autouse=True)
def stub_retrieval(monkeypatch):
    async def fake_retrieve(query, limit=None):
        return _fixture_retrieval(query, limit)

    for module in (
        "app.algorithms.rule_based.engine",
        "app.algorithms.tfidf.engine",
        "app.algorithms.semantic_rag.engine",
    ):
        monkeypatch.setattr(f"{module}.retrieve", fake_retrieve)


def test_health_endpoint():
    response = client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["app_name"] if "app_name" in body else True


def test_safety_endpoint_flags_emergency():
    response = client.post("/api/safety/assess", json={"query": "severe chest pain and shortness of breath"})
    assert response.status_code == 200
    assert response.json()["urgency"] == "emergency"


def test_rule_based_chat_contract():
    response = client.post("/api/chat/rule_based", json={"query": "I have a cough and sore throat"})
    assert response.status_code == 200
    body = response.json()
    assert body["chatbot_id"] == "rule_based"
    assert body["disclaimer"]
    assert body["retrieved_sources"]
    assert body["processing_time_ms"] >= 0
    assert body["detail"]["rules"]


def test_nlp_chat_returns_similarity_scores():
    response = client.post("/api/chat/nlp", json={"query": "asthma wheezing"})
    assert response.status_code == 200
    body = response.json()
    assert body["chatbot_id"] == "nlp"
    assert body["relevance_scores"]
    assert body["detail"]["preprocessing"]["corpus_size"] == 2


def test_unknown_chatbot_rejected():
    response = client.post("/api/chat/unknown", json={"query": "hello"})
    assert response.status_code == 422


def test_short_query_rejected():
    response = client.post("/api/chat/rule_based", json={"query": "a"})
    assert response.status_code == 422


def test_data_reset_disabled_when_flag_off(monkeypatch):
    class LockedSettings:
        allow_data_reset = False

    monkeypatch.setattr("app.api.routes.settings", LockedSettings())
    response = client.delete("/api/evaluation")
    assert response.status_code == 403
    assert "disabled" in response.json()["detail"]


def test_data_reset_allowed_when_flag_on(monkeypatch):
    class OpenSettings:
        allow_data_reset = True

    monkeypatch.setattr("app.api.routes.settings", OpenSettings())
    response = client.delete("/api/evaluation")
    assert response.status_code == 200
    assert response.json()["status"] == "cleared"


def test_emergency_phrasing_outside_lexicon_still_escalates():
    response = client.post("/api/chat/rule_based", json={"query": "my lips are blue and i cant breathe"})
    assert response.status_code == 200
    assert response.json()["urgency_level"] == "emergency"
