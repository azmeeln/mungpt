# Deploying MunGPT

Two pieces, two hosts:

| Piece | Host | Status |
|---|---|---|
| React UI (`frontend/`) | Netlify | live: https://mungpt.netlify.app |
| FastAPI API (`backend/`) | Render (or any Docker host) | **not deployed yet** |

Netlify cannot run the API: it is Python with FastAPI, Pydantic, scikit-learn and
an ONNX embedding runtime. Netlify Functions only run JavaScript/TypeScript, so
the static build ships a deliberate `/api/*` → 503 JSON fallback
(`netlify/functions/api-offline.js`) that makes the UI say "API offline" instead
of parsing `index.html` as JSON.

## 1. GitHub

```bash
git remote -v            # origin → github.com/azmeeln/mungpt
git push
```

## 2. Netlify (UI)

Already deployed from the local build:

```bash
netlify status
netlify deploy --build --prod
```

`netlify.toml` defines:

- build command `cd frontend && npm ci && npm run build`
- publish directory `frontend/dist`
- functions directory `netlify/functions`
- SPA fallback and the `/api/*` offline fallback

`npm ci` fails on Windows if the Vite dev server is running (the
`lightningcss` native binary is locked). Stop the dev server before deploying.

## 3. Render (API)

`render.yaml` is a one-click blueprint:

1. Render → **New** → **Blueprint** → pick `azmeeln/mungpt`.
2. Set `MUNGPT_CORS_ORIGINS` to `https://mungpt.netlify.app`.
3. Optionally set `MUNGPT_LLM_API_KEY` to enable grounded generation.
4. Wait for `/api/health` to return `{"status":"ok"}`.

Free Render instances have an ephemeral filesystem, so the SQLite evaluation
history resets on redeploy. Attach a paid disk and set `MUNGPT_DB_PATH` if the
metrics need to persist.

## 4. Point the UI at the API

In Netlify → Site configuration → Environment variables:

```
VITE_API_BASE = https://<your-service>.onrender.com/api
```

Then redeploy (deploys are build-time: Vite inlines the variable).

Alternative without rebuilding the frontend: add a Netlify redirect instead of
`VITE_API_BASE`:

```toml
[[redirects]]
  from = "/api/*"
  to = "https://<your-service>.onrender.com/api/:splat"
  status = 200
  force = true
```

Remove or order it above the `api-offline` redirect.

## 5. Verify

```bash
curl https://mungpt.netlify.app/                      # 200 HTML
curl https://mungpt.netlify.app/api/health            # 200 JSON once wired
curl https://mungpt.netlify.app/app/compare           # SPA fallback 200
```

Open the site: the topbar pill should read **API online** and a chat request
should return sources.
