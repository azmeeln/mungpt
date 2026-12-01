# MunGPT — API documentation

Base URL (development): `http://127.0.0.1:8010/api`
Interactive schema: `/docs` (Swagger UI, FastAPI-generated).

All responses are JSON. Errors use `{"detail": "..."}` and never include stack
traces or secrets.

## GET /api/health

```json
{
  "status": "ok",
  "version": "1.0.0",
  "environment": "development",
  "timestamp": "2026-12-01T17:12:47+00:00",
  "llm_configured": false,
  "embedding_model": "sentence-transformers/all-MiniLM-L6-v2",
  "database": "sqlite"
}
```

## GET /api/config

Non-secret runtime configuration: app version, embedding model, retrieval limits,
LLM provider/model **only when configured**, emergency number, privacy flags.

## POST /api/chat/{chatbot_id}

`chatbot_id` ∈ `rule_based | nlp | semantic`.

```json
{ "query": "I have had a cough and sore throat for three days", "limit": 10 }
```

Response (`ChatResponse`):

| Field | Meaning |
|---|---|
| `chatbot_id`, `algorithm_name` | identity |
| `response_text` | answer text (Markdown subset) |
| `urgency_level` | `emergency / urgent / non_emergency / insufficient_information` |
| `safety_flags[]` | `rule_id`, `category`, `label`, `evidence`, `severity` |
| `retrieved_sources[]` | normalised documents with `source`, `title`, `summary`, `url`, `retrieved_at` |
| `relevance_scores[]` | algorithm-specific scores, aligned with sources |
| `processing_time_ms`, `api_latency_ms` | measured, not estimated |
| `confidence_explanation` | explicit limitation statement |
| `source_statuses[]` | per-provider status for this request |
| `detail` | algorithm diagnostics (rules, ranking, preprocessing) |
| `generation_status` | `not_configured / llm_unavailable / llm_error_<code> / generated / no_context` |
| `interaction_id` | row id in the evaluation store |

## POST /api/compare

Same request body. Runs the three algorithms concurrently against one retrievable
document pool.

```json
{
  "query": "...",
  "results": [ChatResponse, ChatResponse, ChatResponse],
  "comparison": {
    "wall_time_ms": 4912,
    "fastest_algorithm": "nlp",
    "most_documents": "rule_based",
    "safety_agreement": true,
    "urgency_variants": ["non_emergency"],
    "document_count_spread": 0,
    "notes": ["..."]
  }
}
```

## POST /api/safety/assess

Returns the `SafetyAssessment` alone (used for testing escalation logic).

## GET /api/sources

Runs a live probe of all five providers.

```json
{
  "checked_at": "2026-12-01T17:14:07+00:00",
  "overall": "operational",
  "sources": [
    {
      "key": "medlineplus",
      "name": "MedlinePlus Health Topics",
      "provider": "U.S. National Library of Medicine / NIH",
      "status": "connected",
      "detail": "Health topic search responded",
      "documents": 2,
      "last_success": "2026-12-01T17:14:07+00:00",
      "documentation": "https://medlineplus.gov/about/developers/webservices/",
      "purpose": "Health topics, patient education and condition overviews"
    }
  ],
  "cache": { "entries": 6, "ttl_seconds": 900 }
}
```

`status` ∈ `connected | degraded | unavailable | not_configured`.

## GET /api/evaluation/summary

Operational aggregates: totals, per-algorithm latency (avg, p95), urgency
distribution, API latency, emergency rate, retrieval metrics (only when judgments
exist), recent evaluations and a methodology note.

## GET /api/evaluation/interactions?limit=30&chatbot_id=nlp

Raw recorded interactions. `query` is `"[not persisted — privacy default]"` unless
`MUNGPT_PERSIST_CONVERSATIONS=true`.

## POST /api/evaluation/judgments

```json
{
  "interaction_id": 12,
  "relevant_document_ids": ["mlp-abc123"],
  "graded_relevance": { "mlp-abc123": 2 },
  "evaluator": "console-user"
}
```

Judgments are the only source of Precision@K / MRR / nDCG. No ground truth is
generated automatically.

## POST /api/evaluation/benchmark

```json
{ "queries": ["...", "...", "..."] }
```

Runs 1–5 queries through `/compare` sequentially, records every execution and
returns per-query, per-algorithm timings. Bounded to protect upstream APIs.

## DELETE /api/evaluation

Deletes all interactions and judgments.

## Rate limiting

40 mutating requests per minute per client IP (in-process sliding window). Exceeding
it returns HTTP 429 with a human-readable `detail`.

## Provider failure semantics

| Situation | Behaviour |
|---|---|
| Timeout / transport error | retried with exponential backoff, then `unavailable` |
| HTTP 429 | honours `Retry-After` (capped at 10 s) |
| openFDA 404 | treated as "no records", not an outage |
| MedlinePlus Connect without a code | `not_configured`, never guessed |
