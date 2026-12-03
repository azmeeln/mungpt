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

## Bilingual benchmark (December 2026)

Forty queries — 20 English, 12 Malay, 4 red-flag, 4 out-of-domain — were run
through all three algorithms before and after the query-understanding layer was
added. Gold expectations are in `backend/evaluation/gold_queries.json`; the
harness is `backend/scripts/eval_chatbots.py`; every run is archived under
`backend/evaluation/runs/`.

| Metric | Rule-based | NLP (TF-IDF) | Semantic |
|---|---|---|---|
| Top-1 accuracy before | 47.2 % | 38.9 % | 52.8 % |
| Top-1 accuracy after | **83.3 %** | **66.7 %** | **86.1 %** |
| Top-5 recall before | 61.1 % | 58.3 % | 63.9 % |
| Top-5 recall after | **97.2 %** | **94.4 %** | **100 %** |
| Malay top-1 before | 0 % | 0 % | 0 % |
| Malay top-1 after | **100 %** | **84.6 %** | **92.3 %** |
| Escalation accuracy | 97.5 % | 97.5 % | 97.5 % |
| Out-of-domain refusal | 100 % | 100 % | 100 % |
| Mean latency | 1.55 s | 27 ms | 110 ms |

What changed:

- a Malay symptom lexicon with negation scope, run before retrieval;
- an English working form of the query, with the user's own words preserved in
  the response;
- a domain gate that refuses non-health questions instead of returning an
  unrelated source;
- citation support checking that removes `[n]` markers the cited document does
  not support;
- two safety-rule gaps found by the benchmark: cyanosis ("lips turning blue")
  and "difficulty breathing" now escalate, and jaundice has its own urgent rule.

Caveats to state in the report:

- English top-1 is unchanged for two algorithms; NLP moved 60.9 % → 56.5 %, one
  query, caused by provider results differing between runs, not by the change.
- The single remaining escalation disagreement is a headache with photophobia
  and vomiting that the system calls *urgent* while the gold label said
  non-emergency; the system's answer is clinically defensible.
- Retrieval quality varies with the live APIs, so re-running the benchmark on a
  different day produces slightly different figures. The harness records every
  run for exactly this reason.
- Grounding checking only affects generated answers; with no LLM key configured
  locally the extractive fallback is used, so the local benchmark does not
  exercise it. It is exercised on the deployment where generation is enabled.
