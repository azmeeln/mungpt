# MunGPT — Limitations

MunGPT is an academic research prototype. The following limitations are stated in
the product itself, not only in this document.

## Clinical

- **No diagnosis.** The platform never claims to identify a condition. Rule
  matches are described as "patterns", terminology matches are not diagnoses, and
  similarity scores are not disease probabilities.
- **No prescribing.** No dosage, no medicine recommendations, no advice to stop
  prescribed treatment.
- **Small rule base.** 40 symptom concepts and 18 rules, English-only. Coverage is
  intentionally conservative; unknown phrasing yields "insufficient information".
- **No clinical validation.** No patient records, no clinician panel, no
  sensitivity/specificity study. Claiming accuracy would be unsupported.
- **Safety engine is rule-based.** It covers documented emergency warning signs
  and deliberate combinations, but it cannot enumerate every presentation. A
  missing escalation is a known failure mode of any finite rule set.

## Retrieval and algorithms

- **TF-IDF** cannot represent synonyms, word order or negation. Out-of-vocabulary
  terms score zero, which is reported in the NLP diagnostics panel.
- **Embeddings** `all-MiniLM-L6-v2` is a general-purpose sentence transformer, not
  a biomedical model. Semantic proximity is not clinical relevance. It is
  configurable, so results depend on the chosen model.
- **Optional LLM** can produce unsupported statements despite grounding
  instructions. When it is not configured, the platform returns labelled
  extractive summaries instead of pretending to generate.
- **Rule-based ranking heuristics** (topic bonus, penalties for literature and
  drug-reference titles, medicine-title penalty) are design choices for triage
  usefulness; they are documented and visible in code.
- **Single-flight retrieval** shares documents across algorithms in a comparison;
  this removes network contention but means all three see the same cached pool.

## Data and infrastructure

- **Live APIs.** MedlinePlus, Clinical Tables, openFDA and PubMed can be slow,
  rate limited or temporarily unavailable. The platform reports this rather than
  hiding it, but availability affects every result.
- **No dataset.** There is no CSV, no Kaggle corpus and no static disease table.
  Consequently there is no reproducible fixed corpus; runs differ over time.
- **Cache.** In-process TTL cache (900 s default) is not shared across processes,
  so a multi-worker deployment would duplicate upstream calls.
- **SQLite.** Adequate for a single-node research prototype; not a production
  store and not encrypted at rest.
- **Rate limiting** is per-process and in-memory.

## Privacy

- Conversations are not persisted by default; only a hash, timings, doc ids and
  urgency are stored. With `MUNGPT_PERSIST_CONVERSATIONS` enabled, query text is
  stored in plaintext SQLite.
- The LLM provider, if configured, receives the query and selected context.
- No authentication layer is included; the workspace is a guest research session.

## Scope

- No user accounts, no multi-tenancy, no clinician workflow, no EHR integration.
- No FHIR resources are consumed beyond MedlinePlus Connect's code lookup.
- No mobile native app; responsive web only.
