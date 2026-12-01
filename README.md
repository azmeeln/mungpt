# MunGPT

**Intelligent Healthcare. Powered by AI.**

An academic research platform that implements and compares three independent
approaches to healthcare natural-language interaction:

| Chatbot | Algorithm |
|---|---|
| MunGPT Rule-Based | Expert system + decision tree with a full rule trace |
| MunGPT NLP | TF-IDF + cosine similarity over live retrieved documents |
| MunGPT Semantic | Sentence embeddings + semantic search + retrieval-augmented generation |

All three share one retrieval layer (five live medical APIs) and one safety engine.
There are no CSV datasets and no bundled disease corpus.

> MunGPT is an academic research prototype for healthcare information and
> preliminary symptom guidance. It is not a substitute for professional medical
> assessment, diagnosis, or treatment. In an emergency, contact emergency services
> (default 999, Malaysia — configurable).

## Features

- Premium healthcare SaaS interface: light, airy design system built on a blurred
  clinic-corridor backdrop, blended DNA hero artwork and hexagon/ECG textures,
  with Framer Motion transitions, responsive layouts, accessible contrast and
  reduced-motion support.
- Three dedicated chat surfaces with algorithm-specific technical panels
  (decision path, TF-IDF diagnostics, semantic diagnostics).
- Side-by-side comparison of the same query across all three algorithms, with real
  latency, retrieval counts and safety agreement.
- Research analytics from real executions only: latency, urgency distribution,
  per-algorithm operational comparison, and human-judged retrieval metrics.
- Live provider health page with connected / degraded / unavailable /
  not-configured states.
- Emergency escalation before any algorithm output, with negation-aware red-flag
  detection.

## Stack

Frontend: React 19, Vite, Tailwind CSS 4, Framer Motion, Lucide, Recharts,
React Router.
Backend: Python 3.13, FastAPI, Pydantic, httpx, scikit-learn, fastembed (ONNX),
SQLite.
APIs: MedlinePlus Web Service, NLM Clinical Tables, openFDA, NCBI E-utilities,
MedlinePlus Connect.

## Quick start (Windows / macOS / Linux)

### 1. Backend

```bash
cd backend
python -m venv .venv           # optional but recommended
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp ../.env.example ../.env     # then edit if you want an LLM key
python -m uvicorn app.main:app --reload --port 8010
```

The first semantic request downloads the MiniLM ONNX model (~90 MB) into the
Hugging Face cache. It is then reused.

### 2. Frontend

```bash
cd frontend
npm install
npm run dev
```

Open <http://localhost:5173>. The Vite dev server proxies `/api` to
`http://127.0.0.1:8010`.

### 3. Production build (single origin)

```bash
cd frontend && npm run build
cd ../backend && python -m uvicorn app.main:app --port 8010
```

FastAPI serves `frontend/dist` when it exists, so <http://127.0.0.1:8010> is the
whole application.

### Docker

```bash
docker compose up --build
```

Application on <http://localhost:8010>.

## Configuration

Copy `.env.example` to `.env` (or export variables) — every setting is optional.

| Variable | Default | Purpose |
|---|---|---|
| `MUNGPT_ENV` | `development` | environment label |
| `MUNGPT_RETRIEVAL_LIMIT` | `10` | retrieved document cap |
| `MUNGPT_CACHE_TTL` | `900` | provider cache seconds |
| `MUNGPT_EMBEDDING_MODEL` | `sentence-transformers/all-MiniLM-L6-v2` | embedding model |
| `MUNGPT_SEMANTIC_TOP_K` | `4` | context documents |
| `MUNGPT_SEMANTIC_THRESHOLD` | `0.18` | minimum similarity |
| `MUNGPT_LLM_PROVIDER` | `deepseek` | OpenAI-compatible provider label |
| `MUNGPT_LLM_API_KEY` | *(empty)* | enables grounded generation |
| `MUNGPT_LLM_BASE_URL` | `https://api.deepseek.com` | LLM base URL |
| `MUNGPT_LLM_MODEL` | `deepseek-chat` | model name |
| `MUNGPT_EMERGENCY_NUMBER` | `999` | escalation number |
| `MUNGPT_PERSIST_CONVERSATIONS` | `false` | store query text |
| `OPENFDA_API_KEY` / `NCBI_EMAIL` / `NCBI_API_KEY` | *(empty)* | optional provider keys |

Without an LLM key the semantic chatbot returns clearly labelled retrieval-only
summaries. It never fakes generation.

## Tests

```bash
cd backend
python -m pytest -q
```

26 tests cover safety rules, negation handling, the rule engine, TF-IDF ranking,
the retrieval helpers and the API contracts (providers stubbed for determinism).

## Project layout

```
frontend/   React app (pages, components, design tokens)
backend/    FastAPI app (algorithms, safety, integrations, evaluation)
docs/       architecture, algorithms, API, methodology, evaluation, limitations
scripts/    helper scripts
```

## Documentation

- [docs/architecture.md](docs/architecture.md)
- [docs/algorithms.md](docs/algorithms.md)
- [docs/api_documentation.md](docs/api_documentation.md)
- [docs/methodology.md](docs/methodology.md)
- [docs/evaluation.md](docs/evaluation.md)
- [docs/limitations.md](docs/limitations.md)

## Screenshots

Reference captures from the running application are in
[docs/screenshots](docs/screenshots): landing, dashboard, rule-based chat with the
decision path open, live comparison, research analytics, API sources, in-app
documentation.

## Status

Implemented and verified: three independent algorithms, shared safety engine, five
live API integrations with health checks, comparison endpoint, evaluation store,
analytics with human judgments, full frontend with dark/light themes, responsive
layout, tests. Known gaps are listed in [docs/limitations.md](docs/limitations.md)
and in `DEVELOPMENT_LOG.md`.

## Attribution

Health information is retrieved from U.S. National Library of Medicine
(MedlinePlus, Clinical Tables, Connect) and NCBI PubMed; drug information from
U.S. Food and Drug Administration (openFDA). MunGPT is not affiliated with these
organisations.
