# MunGPT — Algorithms

All three implementations receive the same `ChatRequest`, the same safety
assessment and the same retrieved document pool. They differ in representation,
ranking and failure behaviour.

## 1. Rule-Based Expert System (`rule_based`)

**Knowledge base.** 40 symptom concepts, each with synonyms and a body system.
14 specific cluster rules, 4 fallback rules, 6 context modifiers. No CSV, no
disease dataset — the rules are documented in code and auditable.

**Extraction.** `extract_symptoms` matches synonym phrases with a negation window
of three tokens after a negator, stopping at contrast words (`but`, `however`,
`just`). "cannot" is deliberately not a negator: "cannot breathe" is a finding.

**Decision tree.**

```
S1 safety urgency        (shared engine)
S2 symptom extraction    (present / denied counts)
S3 cluster rules         (specific rules first; fallback only if none fired)
S4 triage                max(safety, cluster urgency)
```

**Output.** Triage category, matched patterns with generic advice, the exact rule
ids and evidence, a ranked shortlist of references, and a coverage explanation.
Citations are ranked with explicit heuristics: title match (capped at three
terms), exact topic-in-title bonus, penalties for literature and drug-reference
titles. These heuristics are part of the rule-based design and are documented.

**Failure mode.** Fails closed: unknown wording produces "insufficient
information" rather than a guess.

## 2. TF-IDF + Cosine Similarity (`nlp`)

**Pipeline.**

1. Normalise (lowercase, strip accents/punctuation).
2. Remove a medical-aware stopword list.
3. Conservative suffix stemming (no external corpus needed).
4. `TfidfVectorizer(ngram_range=(1,2), sublinear_tf=True, max_features=4000)` fit
   on the retrieved corpus only.
5. Transform the query, `linear_kernel` (cosine on L2-normalised rows).
6. Rank, threshold at 0.08, report out-of-vocabulary terms.

**Interpretation.** Scores measure shared vocabulary. They are not disease
probabilities and are labelled as such in the UI.

**Failure mode.** Unseen vocabulary contributes zero; synonyms are invisible.

## 3. Sentence Embeddings + RAG (`semantic`)

**Embedding.** `sentence-transformers/all-MiniLM-L6-v2` (384-d) served through
ONNX (`fastembed`). Query and each document are embedded per request; vectors are
L2-normalised and compared with a dot product.

**Selection.** Top-k above `MUNGPT_SEMANTIC_THRESHOLD` (default 0.18), capped at
`MUNGPT_SEMANTIC_TOP_K` (default 4).

**Generation.** If `MUNGPT_LLM_API_KEY` is set, an OpenAI-compatible chat
completion is called with a system prompt that forbids diagnosis, dosage advice
and unsupported claims, and requires `[n]` citations. Otherwise the engine returns
an explicitly labelled extractive summary.

**Failure mode.** If the LLM fails or is absent, `generation_status` is
`not_configured` / `llm_unavailable` and the response says so. The platform never
pretends generation succeeded.

## Comparison summary

| Aspect | Rule-Based | NLP | Semantic |
|---|---|---|---|
| Representation | Curated concepts | Sparse TF-IDF | Dense embeddings |
| Ranking | Rule scores | Cosine similarity | Cosine similarity |
| Negation | Explicit | None | Implicit |
| Unseen wording | Fails closed | Scores zero | Generalises |
| Explainability | Rule trace | Term/OOV diagnostics | Similarity + context |
| Extra compute | Negligible | Low | Embedding model |
