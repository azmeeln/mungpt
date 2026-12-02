# Deploying MunGPT

Live now:

| Piece | Host | URL |
|---|---|---|
| React UI | Netlify | https://mungpt.netlify.app |
| FastAPI API | Render (Docker, free) | https://mungpt-api.onrender.com |

Quick verification:

```bash
curl -s https://mungpt-api.onrender.com/api/health
curl -s -D - -o /dev/null -X OPTIONS \
  -H "Origin: https://mungpt.netlify.app" \
  -H "Access-Control-Request-Method: POST" \
  https://mungpt-api.onrender.com/api/chat/rule_based | grep -i access-control-allow-origin
```

## What each host runs

- **Netlify** — `frontend/dist` plus one function (`api-offline`) used only when
  no backend URL is configured. Build settings live in `netlify.toml`.
- **Render** — `backend/Dockerfile` (API-only image). Free plan, Singapore,
  health check `/api/health`, auto-deploy on `main`.

## Gotchas found during the first deploy

1. **Render ignores `envVars` supplied inside `serviceDetails` on create.** The
   service came up with no environment, so CORS allowed only localhost and the
   browser showed `API offline` / `Failed to fetch`. Fix: set them explicitly.

   ```bash
   curl -X PUT https://api.render.com/v1/services/<service-id>/env-vars \
     -H "Authorization: Bearer $RENDER_API_KEY" \
     -H "Content-Type: application/json" \
     -d '[{"key":"MUNGPT_CORS_ORIGINS","value":"https://mungpt.netlify.app"}]'
   ```

   Then trigger a deploy — env changes only apply on a new deploy.

2. **`npm ci` fails if the Vite dev server is running** (locked `lightningcss`
   native binary). Stop the dev server before `netlify deploy --build`.

3. **Vite inlines `VITE_API_BASE` at build time**, so changing it in Netlify
   requires a redeploy, not just a save.

4. **Render free instances sleep** after ~15 minutes idle. The first request
   afterwards can take 30–60 s (container boot + embedding model download on the
   first semantic call). Warm requests are ~1–3 s.

5. **Netlify teams default to "require SSO"** — a new site returns 401 until
   Site configuration → Access & security → Visitor access is set to Public.

## Wiring the API URL

Netlify → Site configuration → Environment variables:

```
VITE_API_BASE = https://mungpt-api.onrender.com/api
```

Then redeploy. Alternatively proxy through Netlify:

```toml
[[redirects]]
  from = "/api/*"
  to = "https://mungpt-api.onrender.com/api/:splat"
  status = 200
  force = true
```

Place it above the `api-offline` redirect. CORS is then unnecessary, but
`MUNGPT_CORS_ORIGINS` should still list the site origin.

## Persistence

Render free has an ephemeral filesystem: the SQLite evaluation history resets on
every deploy/restart. Attach a paid disk and set `MUNGPT_DB_PATH` to keep the
research metrics.

## Optional LLM

The semantic chatbot's generation step is enabled when an OpenAI-compatible key is
present. The live deployment uses DeepSeek:

```
MUNGPT_LLM_API_KEY = sk-…
MUNGPT_LLM_MODEL   = deepseek-chat      # default
MUNGPT_LLM_BASE_URL= https://api.deepseek.com   # default
```

Behaviour with generation enabled:

- the LLM receives only the retrieved context and must cite `[n]`;
- if the context does not answer the question, it says so instead of inventing
  (verified: asking for symptoms absent from the retrieved summaries produced an
  explicit "the provided sources do not list…" answer);
- safety still runs first, so an emergency classification is unchanged by the LLM;
- failures return `generation_status: llm_error_<code>` and fall back to the
  labelled extractive summary — the request never fails because of the LLM.

Set a spend cap on the provider: the site is public and the API allows 40 POSTs per
minute per IP.

