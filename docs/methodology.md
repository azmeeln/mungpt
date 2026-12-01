# MunGPT — Research methodology

## Research question

Does the choice of language-understanding strategy — explicit rules, sparse
lexical retrieval, or dense semantic retrieval — change what a healthcare
information chatbot can retrieve, explain, and safely refuse?

## Controlled variables

Held constant across all three conditions:

- the user query (identical string);
- the retrieval layer, search-term extraction and provider set;
- the document pool for that query (single-flight retrieval);
- the safety engine and its urgency classification;
- the response schema, disclaimer and evaluation store.

Changed by design:

- representation (rules / TF-IDF / embeddings);
- ranking function;
- selection size and threshold;
- generation (extractive only / optional LLM).

## Procedure

1. A query is submitted through `/api/chat/{bot}` or `/api/compare`.
2. The safety engine classifies urgency before retrieval.
3. The retrieval layer fans out to MedlinePlus, NLM Clinical Tables, openFDA,
   PubMed and (when a clinical code is present) MedlinePlus Connect.
4. The algorithm ranks/selections documents and composes a response with citations.
5. Timing, document count, urgency and safety flags are recorded in SQLite.

The three-query benchmark in `/api/evaluation/benchmark` executes the same
procedure for every algorithm so the analytics dashboard has comparable records.

## Measures

**Operational (automatic).** End-to-end processing time, API retrieval latency,
document counts, urgency distribution, emergency escalation rate, LLM usage.

**Retrieval quality (human-labelled).** Precision@K, MRR and nDCG computed from
judgments recorded in the console. A judgment marks which of the recorded document
ids were relevant to the query.

**Safety behaviour (rule-level).** Which rules fired, whether an emergency was
escalated, and whether negation suppressed a finding. Unit tests cover the
documented cases.

## What is deliberately not measured

- Clinical accuracy, sensitivity or specificity: no ground-truth diagnosis exists
  for free-text queries, and none was invented.
- Disease probability from similarity scores: cosine similarity is not a
  probability and is never presented as one.
- User satisfaction: no human-factors study was conducted.

## Threats to validity

- Provider content changes between runs; cached responses (900 s TTL) reduce but
  do not remove variance.
- The rule base is small and English-only, so rule-based coverage is a design
  choice rather than an empirical ceiling.
- Query sets are small; results illustrate behaviour, not population statistics.
- LLM generation, when enabled, introduces model-specific variance that the
  retrieval-only condition does not have.
