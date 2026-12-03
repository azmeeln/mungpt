# MunGPT — Development log

Chronological record of real work, including failures and how they were resolved.
Everything below was executed on the development host (Windows 11, Python 3.13.9,
Node 26.12.1).

## Phase 1 — Environment inspection

- Python 3.13.9 (Anaconda), Node 26.12.1, npm 12.2.2 available.
- Present: pydantic 2.12.4, httpx 0.28.1, scikit-learn 1.7.2, numpy 2.3.5, lxml 5.3.0.
- Missing: fastapi, uvicorn, sentence-transformers, torch, onnxruntime.
- Decision: use `fastembed` (ONNX) instead of `sentence-transformers`/torch. It
  runs the same `all-MiniLM-L6-v2` weights in 384 dimensions without a 2.5 GB
  torch install. Verified inference: 2 texts → vectors in 8.3 s cold, ~0.2 s warm;
  cosine between unrelated sentences 0.204.
- No existing MunGPT directory; project created at `C:\Users\azmee\MunGPT`.

## Phase 2 — API verification (live, before writing integrations)

| Provider | Probe | Result |
|---|---|---|
| MedlinePlus | `wsearch.nlm.nih.gov/ws/query?db=healthTopics&term=diabetes` | XML, 296 results, title/FullSummary/URL fields confirmed |
| Clinical Tables | `/api/conditions/v3/search?terms=asthma` | JSON array `[count, ids, null, [[names]]]` confirmed; `df=code` returns empty, so ICD-10 codes are **not** exposed — no mapping invented |
| openFDA labels | `drug/label.json?search=openfda.generic_name:metformin` | JSON, `meta.results` + results confirmed |
| openFDA events | `drug/event.json?count=patient.reaction...` | JSON counts confirmed; 404 semantics noted for "no records" |
| PubMed | `esearch` + `esummary` | JSON confirmed, PMID → title/journal/date |
| MedlinePlus Connect | ICD-10-CM `E11.9` | JSON feed with 3 entries confirmed; requires a real code |

## Phase 3 — Backend

Implemented: config, schemas, HTTP client (timeout/retry/backoff/429/cache),
five provider modules, shared retrieval with single-flight, safety engine, three
algorithms, evaluation store, API routes, rate limiting, SPA serving.

First end-to-end run of `/api/chat/rule_based` succeeded but revealed three
problems:

1. **Stale server.** A `uvicorn --reload` instance on port 8000 never picked up
   edits; the old process kept serving. Diagnosed by comparing a fresh
   `python -c` call (which worked) with the live endpoint (which did not).
   Resolution: killed the listener PID tree (`taskkill /F /T`) and moved
   development to port 8010 with a plain (non-reload) server.
2. **MedlinePlus multi-term queries.** Joining terms ("cough sore throat runny")
   returned Flu/Fifth Disease instead of Cough/Common Cold. Changed to one query
   per term, merged and de-duplicated.
3. **Clinical Tables returned 0** for multi-word joins. Changed to a single-term
   lookup, matching how the API is designed.

Additional fixes after visual QA:

- Rule-based citations surfaced literature case reports first. Added explicit,
  documented ranking heuristics: title matches capped at three terms, topic-in-title
  bonus, penalties for literature (−4) and drug-reference titles (−4), medicine-title
  penalty (−5).
- Cough + fever matched no rule and produced "insufficient information". Added four
  fallback rules (cough, fever, headache, abdominal discomfort) that run only when no
  specific cluster fired.
- Negation scope was too wide: "no chest pain but severe headache" suppressed the
  headache. Reimplemented as a three-token forward window that stops at contrast
  words. Also removed "cannot"/"can't" from the negator list, because "cannot keep
  fluids down" is a finding (this had blocked urgent escalation SF-011).
- Two cluster rules referenced symptom keys that did not exist (`chills`,
  `congestion`, `skin redness`). Found with a script that cross-checks every rule
  against `SYMPTOM_INDEX`, then fixed. A duplicate required/supporting key inflated
  match counts; de-duplicated.
- Comparison timings were distorted because three algorithms fetched the same
  documents concurrently. Added single-flight retrieval keyed by query+limit; each
  caller gets a deep copy.

## Phase 4 — Frontend

Design tokens, Tailwind 4 theme mapping, dark/light palettes, motion primitives.
Pages: Landing, Dashboard, Chat (3 variants), Compare, Analytics, Sources,
Settings, Docs. Landing uses a canvas neural field that respects
`prefers-reduced-motion` and pauses when the tab is hidden.

QA findings and fixes:

- Markdown `*italic*` rendered literally → added italic support to the safe
  renderer (no HTML injection).
- Mobile landing logo subtitle wrapped to three lines → hidden below `sm`; added a
  mobile navigation drawer.
- Mobile chat showed the bot name twice and auto-scrolled the welcome card out of
  view → hid the duplicate header on mobile, only auto-scroll when messages exist.
- Textarea placeholder was clipped by the send button → shortened and padded.
- Bundle was 986 KB in one chunk → route-level `React.lazy` so charts only load
  inside the workspace.

Verified in a real browser at 1440×900 and 390×844: landing, dashboard, rule-based
chat with decision path open, comparison with three live results, analytics with
33 recorded interactions, sources page (5/5 connected), light theme.

## Phase 5 — Tests

`python -m pytest -q` → **26 passed** (safety, rule engine, TF-IDF, retrieval
helpers, API contracts). API tests stub retrieval so they are deterministic and do
not depend on provider uptime.

## Phase 6 — Documents

README, architecture, algorithms, API reference, methodology, evaluation,
limitations, this log, Dockerfile, docker-compose.

## Phase 7 — Final verification

- `python -m pytest -q` → 26 passed.
- Browser sweep of all nine routes with `window.onerror`, `unhandledrejection`
  and `console.error` hooks installed **before** navigation → 0 errors.
- Production build verified on a single origin: `GET /`, `GET /app/compare`
  (SPA fallback), hashed asset and `GET /api/config` all return 200 from
  `http://127.0.0.1:8010`.
- Bundle split by route: entry 458 kB (147 kB gzip); Recharts isolated in the
  lazy `Analytics` chunk (467 kB), so charts never load on the landing page.
- Captured seven reference screenshots into `docs/screenshots/`.
- Confirmed tailwind utility overrides by moving component classes into
  `@layer components` (a responsive `md:hidden` was previously beaten by the
  unlayered `.btn` display rule — the mobile menu button appeared on desktop).

## Phase 8 — Visual identity revision (light, colourful, clinical)

The original dark-navy palette read as "plain blue". Rebuilt the visual language
against the supplied healthcare reference:

- Light becomes the default theme; dark is retained as a low-light variant with
  the same token contract.
- New token set adds rose, amber, sky and mint alongside blue/teal/violet, plus
  `--glow-*`, `--panel`, `--shadow-soft` and `--logo-bg`.
- Page background is a fixed three-stop radial glow rather than a flat fill.
- `.mesh-hero` (blue → mint → lilac → peach) drives the landing hero and the
  hero visual panel; `.mesh-band` separates long sections without hard edges.
- `.stat-strip` reproduces the frosted statistics bar from the reference.
- Chatbot cards tint per algorithm (`--bot`) and glow in that colour on hover.
- Sidebar gets a soft vertical gradient and scrolls instead of clipping its
  safety note at 900 px height.
- Provider cards keep semantic status colours but use distinct provider accents.
- Logo tile now resolves `--logo-bg` per theme, so the mark works on white.

Verified: light + dark at 1440×900, mobile 390×844 with no horizontal overflow,
charts re-checked after the palette change (custom legend replaces the default
grey Recharts legend).

## Phase 9 — Photographic identity (blended imagery, single theme)

Design-only change; no API, algorithm or evaluation behaviour was touched.

- **Assets.** Three supplied images were prepared into `frontend/public/assets`:
  the blurred clinic corridor (`corridor.jpg`, 2× upscale), the DNA/human
  artwork (`hero-dna.png`, near-white background converted to alpha, neutral
  residue removed, feathered with `mask-image`), and the hexagon/ECG pattern
  (`pattern-hex.png`, baked checkerboard removed by isolating blue ink and
  re-tinting to the palette blue).
- **Backdrop.** `components/Backdrop.jsx` renders two fixed layers behind every
  route: the corridor at 40 % opacity with 2.5 px blur and a vertical mask, then
  a colour wash (blue/teal radials + white gradient) so cards stay readable.
- **Hero.** The framed hero card was removed. The DNA artwork now sits on the
  page itself: `background-size: cover`, `mix-blend-mode: multiply` (kills any
  residual white box), and an elliptical mask that fades all four edges. Glass
  chips moved to the left of the artwork so they never cover the figure.
- **Sections.** `.texture-hex` repeats the hex/ECG pattern at low opacity behind
  "How it works" and "API sources", masked diagonally so it never tiles visibly.
- **Theme mode removed.** The light/dark toggle, `ThemeProvider`, the Settings
  appearance panel and `lib/theme.jsx` were deleted. The app is light-only;
  dark token rules remain in CSS but are dormant.
- **Readability.** A left-to-right white veil (`.hero-veil`) keeps the headline
  crisp while the corridor shows through on the right.

Verified: light-only build, 1440×900 and 390×844 screenshots, 0 console errors
across all routes, image assets served by FastAPI with correct MIME types.

## Phase 10 — Two evidence visuals

Research Analytics answers "what happened", but not "do the algorithms even look at
the same evidence". Two visuals close that gap, and both are computed, not drawn.

- **Evidence overlap matrix.** `store._overlap()` groups stored interactions by
  `query_hash`, then computes the Jaccard index of the document IDs each algorithm
  actually cited. Only queries that ran on at least two algorithms are comparable;
  each pair is averaged over its own samples and reports that count. Exposed as
  `overlap` on `/api/evaluation/summary` and rendered as a 3 × 3 heatmap with the
  sample count in the tooltip. Low overlap is a result, not a fault.
- **Embedding-space projection.** `semantic._projection()` runs an SVD on the
  query vector plus the vectors of its top 8 documents — the same matrix used for
  ranking — and keeps the first two components. Coordinates are normalised to
  [-1, 1]; explained variance is reported under the plot. Rendered as an inline
  SVG in the Semantic analysis panel, with the query as a diamond and documents
  coloured by rank.
- **Rejected:** training-loss curves, gradient-descent animations and a confusion
  matrix of disease classes. Nothing in MunGPT is trained on project data, and
  inventing that visual would misrepresent the method.

Tests: `tests/test_analytics_visuals.py` (overlap from a temporary database,
disjoint case, projection bounds and variance, empty-input case). Suite 32 passed.

Verified against live retrieval: overlap 0.24 for all three pairs over 2 shared
queries (independently recomputed from SQLite), projection 8 points with axis 1 at
32 % and axis 2 at 20 % explained variance.

## Phase 11 — Query understanding and measured improvement

The supervisor asked for improved accuracy and responses after a Malay query
returned an author called "Saya" as a source. The cause was structural: the whole
pipeline (safety lexicon, rule base, retrieval terms) is English, and untranslated
Malay text was tokenised as if it were English.

**What was added**

- `services/language.py` — language detection (heuristic, no model download), a
  Malay symptom lexicon (~55 phrases) with negation scope that stops at contrast
  words, `tidak boleh bernafas` handled as a symptom rather than a negation,
  Malay duration words converted to digits, and an LLM fallback for anything
  outside the lexicon. Results cached per query.
- `services/grounding.py` — citation support checking: a claim is supported only
  when at least half its content words appear in the cited document, so a shared
  disease name is not evidence. Unsupported markers are removed.
- `chat_service` — interprets once per request, screens both the original and the
  English form through the safety engine, refuses non-health questions before
  retrieval, and returns the user's own words in the response.
- Safety gaps found by the benchmark: cyanosis (`lips turning blue`, `grey lips`)
  and `difficulty breathing` now escalate under SF-003; jaundice has its own
  urgent rule, SF-014.
- `scripts/eval_chatbots.py` + `evaluation/gold_queries.json` — 40-query
  bilingual benchmark (20 English, 12 Malay, 4 red-flag, 4 out-of-domain) with
  archived runs and a comparison script.

**Measured, 40 queries × 3 algorithms**

| | Rule-based | NLP | Semantic |
|---|---|---|---|
| Top-1 before → after | 47.2 % → 83.3 % | 38.9 % → 66.7 % | 52.8 % → 86.1 % |
| Top-5 before → after | 61.1 % → 97.2 % | 58.3 % → 94.4 % | 63.9 % → 100 % |
| Malay top-1 before → after | 0 % → 100 % | 0 % → 84.6 % | 0 % → 92.3 % |
| Escalation accuracy | 90 % → 97.5 % | 90 % → 97.5 % | 90 % → 97.5 % |
| Out-of-domain refusal | 90 % → 100 % | 90 % → 100 % | 90 % → 100 % |

Tests: 46 passing (11 new for the language layer, 5 for grounding).

**Not done yet**

- No retrieval reranking; out-of-scope was handled by refusal, not by a relevance
  gate on loose documents.
- Grounding is exercised only where an LLM key is configured; the local benchmark
  runs the extractive fallback.
- Changes are on branch `feature/language-and-grounding`, not merged to `main`,
  so the deployed API still serves the previous behaviour.

## Version 2.0.0

The interface and the pipeline both changed enough that 1.0.0 no longer describes
the system. 2.0.0 covers: the photographic identity and light-only theme; the
research-analytics additions (evidence-overlap matrix, embedding projection,
human-judged retrieval metrics); a bilingual query-understanding layer with a
domain gate; citation support checking; two safety-rule corrections found by
benchmarking; and a 40-query bilingual evaluation harness with archived runs.

The version is served from `/api/config`, so it updates with the API without a
frontend deployment.

## Known issues / not done

- `uvicorn --reload` did not pick up edits reliably on this Windows host; use a
  manual restart (documented) or `--reload --reload-dir app`.
- One zombie listener on port 8000 from the first run could not be killed by PID
  (process vanished while the socket stayed bound); development moved to 8010.
- LLM generation path is implemented but **not exercised** because no API key is
  configured. The fallback path is exercised and labelled correctly.
- No authentication; no multi-user isolation.
- Retrieval metrics require manual judgments; the benchmark stores the runs but
  does not auto-label relevance (by design).
