# MunGPT — Evaluation

## Sources of truth

| Metric class | Source | Shown when |
|---|---|---|
| Latency, document counts, urgency | `interactions` table, written per request | always, if records exist |
| Precision@K, MRR, nDCG | `judgments` table, written by a human | only when judgments exist |
| Emergency rate | urgency column | always, if records exist |
| Clinical accuracy | — | never claimed |

## How to run an evaluation

1. Open **Research Analytics** → **Run 3-query benchmark**.
   This executes a fixed query set through all three algorithms and records every
   execution.
2. In **Recorded interactions**, press **Judge** on a row and tick the documents
   you consider relevant. Save.
3. Reload the page. *Human-judged metrics* now shows Precision@K, MRR and nDCG for
   that algorithm, computed from your judgments only.
4. Use **Refresh** after any additional chats to update the aggregates.

## Metric definitions

- **Precision@K** — relevant documents ÷ retrieved documents for that interaction.
- **MRR** — 1 / rank of the first relevant document (0 if none).
- **nDCG** — DCG over graded relevance (your ticks are graded 2) divided by the
  ideal DCG for the same interaction.

Because each interaction stores its own document ids, judgments are per run and do
not leak across algorithms.

## Interpretation rules used in this project

- A high TF-IDF score means shared vocabulary, not clinical relevance.
- A high embedding similarity means semantic proximity, not truth.
- Rule-based coverage measures how much of the rule base fired, not disease
  probability.
- A safety escalation is a rule outcome, not a diagnosis.
- Differences in latency include retrieval variance unless the cache is warm;
  the UI states API latency separately.

## Unit and contract tests

`backend/tests` (26 tests, `python -m pytest`):

- safety: emergency combinations, stroke signs, negation, urgent-only, self-harm;
- rule base: symptom extraction, negation scope, cluster integrity, ranking;
- TF-IDF: preprocessing, ranking order, out-of-vocabulary reporting, empty corpus;
- retrieval: dedupe, drug-term detection, search-term extraction, negation helpers;
- API: health, safety endpoint, chat contract, comparison validation, 422 handling.

External providers are stubbed in API tests so the suite is deterministic and
offline-safe.
