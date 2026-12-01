/**
 * Stand-in for the FastAPI service on static-only deployments.
 * Returns an explicit JSON error so the UI shows "API offline" instead of
 * trying to parse index.html as JSON.
 */
exports.handler = async () => ({
  statusCode: 503,
  headers: {
    'Content-Type': 'application/json',
    'Cache-Control': 'no-store',
  },
  body: JSON.stringify({
    detail:
      'The MunGPT API is not hosted on this deployment. Start the FastAPI backend locally ' +
      '(python -m uvicorn app.main:app --port 8010) or deploy it separately and point a ' +
      '/api/* redirect in netlify.toml at that URL.',
    status: 'api_not_deployed',
  }),
})
