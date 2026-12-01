# MunGPT — Architecture

## System shape

```
Browser (React 19 + Vite + Tailwind 4)
   │  fetch /api/*
   ▼
FastAPI (app/main.py)
   ├── middleware: CORS, security headers, in-process rate limit
   ├── api/routes.py
   │     /api/chat/{bot}      single algorithm
   │     /api/compare         all three, in parallel
   │     /api/sources         live provider health checks
   │     /api/evaluation/*    metrics, judgments, benchmark
   └── services/chat_service.py
         safety → retrieval (single-flight) → algorithm → evaluation record
```

## Layers

| Layer | Responsibility | Location |
|---|---|---|
| Safety | Red-flag detection, negation scope, urgency | `app/safety/engine.py` |
| Retrieval | Provider fan-out, normalisation, dedupe, cache, single-flight | `app/services/retrieval.py` |
| Providers | One module per external API | `app/integrations/*.py` |
| Algorithms | Three independent implementations | `app/algorithms/*` |
| Evaluation | SQLite metrics + human judgments | `app/database/store.py` |
| Schemas | Pydantic contracts | `app/schemas/models.py` |

## Design decisions

**Shared retrieval, independent ranking.** Fair comparison requires the same
document pool. Retrieval is therefore a service, not part of any algorithm.
Each algorithm still performs its own selection and scoring.

**Single-flight retrieval.** `/api/compare` fires three algorithm calls at once.
Without coalescing they would each hit MedlinePlus/openFDA/NCBI and contend for
the same sockets, which would distort the latency comparison. One in-flight
retrieval is shared per (query, limit); each caller receives a deep copy.

**Safety cannot be lowered.** `chat_service.run_chat` applies
`combine_urgency(safety, algorithm)` after the algorithm returns, so a permissive
algorithm can never downgrade an emergency classification.

**Graceful degradation.** Provider failures produce `degraded` or `unavailable`
statuses on the response. The algorithms answer from whatever documents exist and
say which providers failed. Nothing is fabricated to fill a gap.

**Embeddings run locally.** `fastembed` executes `all-MiniLM-L6-v2` through ONNX
Runtime, so query text is not sent to a third party unless an LLM key is
explicitly configured.

## Data flow for a comparison request

1. `POST /api/compare {query}`.
2. Three `run_chat` coroutines start; each calls `safety.assess(query)`.
3. The first `retrieve(query)` creates a task; the other two await it.
4. Each algorithm ranks the shared documents its own way.
5. Each response is written to `interactions` (query text omitted by default).
6. `CompareResponse.comparison` summarises wall time, fastest algorithm, safety
   agreement and document-count spread.

## Frontend structure

```
src/
  components/Backdrop.jsx   fixed corridor photo + colour wash behind every route
  layouts/AppLayout.jsx     sidebar, topbar, API status, command palette
  pages/Landing.jsx         marketing surface, DNA hero, research framing
  pages/Dashboard.jsx       live status + empty-state-safe statistics
  pages/ChatPage.jsx        shared chat shell, three analysis panels
  pages/Compare.jsx         parallel result columns, mobile tabs
  pages/Analytics.jsx       Recharts + judgments + benchmark runner
  pages/Sources.jsx         provider health cards
  pages/Settings.jsx        config, privacy, data controls
  pages/Docs.jsx            in-app methodology
  components/               Logo, RichText, NeuralField, ui primitives
  lib/api.js                typed fetch helpers, bot registry, formatters
  styles/app.css            tokens, surfaces, backdrop, textures, motion
public/assets/              corridor.jpg, hero-dna.png, pattern-hex.png
```

The app is light-only by design. `Backdrop` is mounted once in `App.jsx` so the
same atmospheric layer sits under both the marketing page and the workspace;
cards remain opaque for readability. Imagery is decorative (`aria-hidden`) and
never carries medical meaning.

Routes are lazy-loaded so the landing page ships a small bundle and the chart
library only loads inside the authenticated workspace.
