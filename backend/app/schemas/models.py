"""Pydantic schemas shared by every MunGPT algorithm and endpoint."""
from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

DISCLAIMER = (
    "MunGPT is an academic research prototype for healthcare information and "
    "preliminary symptom guidance. It is not a substitute for professional "
    "medical assessment, diagnosis, or treatment. In an emergency, contact "
    "emergency services."
)

ChatbotId = Literal["rule_based", "nlp", "semantic"]


class Urgency(str, Enum):
    EMERGENCY = "emergency"
    URGENT = "urgent"
    NON_EMERGENCY = "non_emergency"
    INSUFFICIENT_INFORMATION = "insufficient_information"


class SourceStatusEnum(str, Enum):
    CONNECTED = "connected"
    DEGRADED = "degraded"
    UNAVAILABLE = "unavailable"
    NOT_CONFIGURED = "not_configured"


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class MedicalDocument(BaseModel):
    id: str
    source: str                     # human readable provider name
    source_key: str                 # machine key: medlineplus, openfda, ...
    kind: str                       # health_topic | condition | drug_label | ...
    title: str
    summary: str
    url: str | None = None
    retrieved_at: str = Field(default_factory=utc_now)
    metadata: dict[str, Any] = Field(default_factory=dict)

    @field_validator("summary")
    @classmethod
    def _trim(cls, value: str) -> str:
        value = " ".join(value.split())
        return value[:2600]


class SafetyFlag(BaseModel):
    rule_id: str
    category: str
    label: str
    evidence: str
    severity: Literal["emergency", "urgent", "info"]


class SafetyAssessment(BaseModel):
    urgency: Urgency
    escalated: bool
    flags: list[SafetyFlag] = Field(default_factory=list)
    reasoning: list[str] = Field(default_factory=list)
    message: str = ""
    negated_terms: list[str] = Field(default_factory=list)

    @property
    def red_flag(self) -> bool:
        return any(flag.severity == "emergency" for flag in self.flags)


class SourceStatus(BaseModel):
    key: str
    name: str
    provider: str
    status: SourceStatusEnum
    detail: str = ""
    latency_ms: int | None = None
    documents: int = 0
    last_success: str | None = None
    documentation: str = ""
    endpoint: str = ""
    purpose: str = ""


class RetrievalResult(BaseModel):
    query: str
    terms: list[str]
    documents: list[MedicalDocument]
    sources: list[SourceStatus]
    api_latency_ms: int
    degraded: bool
    errors: list[str] = Field(default_factory=list)


class ChatRequest(BaseModel):
    query: str = Field(min_length=2, max_length=1200)
    limit: int | None = Field(default=None, ge=3, le=25)
    include_debug: bool = True

    @field_validator("query")
    @classmethod
    def _clean_query(cls, value: str) -> str:
        # Control characters (including NUL) break tokenisation and provider URLs;
        # whitespace-only input passes min_length but carries no meaning.
        value = "".join(ch for ch in value if ch == "\n" or ch == "\t" or ch.isprintable())
        value = " ".join(value.split())
        if len(value) < 2:
            raise ValueError("query must contain at least two visible characters")
        return value


class RankedDocument(BaseModel):
    document: MedicalDocument
    score: float
    rank: int


class RuleTrace(BaseModel):
    rule_id: str
    label: str
    fired: bool
    effect: str
    evidence: list[str] = Field(default_factory=list)


class AlgorithmDetail(BaseModel):
    """Algorithm-specific diagnostics rendered in the 'View analysis' panels."""
    preprocessing: dict[str, Any] = Field(default_factory=dict)
    ranking: list[RankedDocument] = Field(default_factory=list)
    rules: list[RuleTrace] = Field(default_factory=list)
    retrieval_terms: list[str] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)


class ChatResponse(BaseModel):
    chatbot_id: ChatbotId
    algorithm_name: str
    algorithm_short: str
    user_query: str
    response_text: str
    urgency_level: Urgency
    safety_flags: list[SafetyFlag] = Field(default_factory=list)
    retrieved_sources: list[MedicalDocument] = Field(default_factory=list)
    relevance_scores: list[float] = Field(default_factory=list)
    processing_time_ms: int
    api_latency_ms: int
    confidence_explanation: str
    disclaimer: str = DISCLAIMER
    safety_message: str = ""
    safety_reasoning: list[str] = Field(default_factory=list)
    source_statuses: list[SourceStatus] = Field(default_factory=list)
    detail: AlgorithmDetail | None = None
    generated_by_llm: bool = False
    llm_provider: str | None = None
    llm_model: str | None = None
    generation_status: str = "not_applicable"
    interaction_id: int | None = None
    created_at: str = Field(default_factory=utc_now)


class CompareResponse(BaseModel):
    query: str
    results: list[ChatResponse]
    comparison: dict[str, Any] = Field(default_factory=dict)
    disclaimer: str = DISCLAIMER


class HealthResponse(BaseModel):
    status: str
    version: str
    environment: str
    timestamp: str
    llm_configured: bool
    embedding_model: str
    database: str
    started_at: str | None = None
    pid: int | None = None


class SourceHealthResponse(BaseModel):
    checked_at: str
    sources: list[SourceStatus]
    overall: str


class EvaluationRecord(BaseModel):
    id: int
    chatbot_id: str
    query: str
    urgency: str
    processing_time_ms: int
    api_latency_ms: int
    retrieved_documents: int
    safety_flags: int
    created_at: str
    llm_used: bool


class EvaluationSummary(BaseModel):
    total_interactions: int
    by_algorithm: list[dict[str, Any]]
    latency: dict[str, Any]
    urgency_distribution: list[dict[str, Any]]
    api_latency: dict[str, Any]
    safety: dict[str, Any]
    retrieval_metrics: dict[str, Any]
    overlap: dict[str, Any] = Field(default_factory=dict)
    evaluations: list[EvaluationRecord]
    methodology_note: str


class JudgmentRequest(BaseModel):
    interaction_id: int
    relevant_document_ids: list[str] = Field(default_factory=list)
    graded_relevance: dict[str, int] = Field(default_factory=dict)
    evaluator: str = "anonymous"


class BenchmarkRequest(BaseModel):
    queries: list[str] = Field(min_length=1, max_length=10)
