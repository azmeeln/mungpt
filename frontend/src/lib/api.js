const BASE = import.meta.env.VITE_API_BASE || '/api'

async function request(path, options = {}) {
  const response = await fetch(`${BASE}${path}`, {
    headers: { 'Content-Type': 'application/json', ...(options.headers || {}) },
    ...options,
  })
  if (!response.ok) {
    let detail = `Request failed (${response.status})`
    try {
      const body = await response.json()
      if (body?.detail) detail = typeof body.detail === 'string' ? body.detail : JSON.stringify(body.detail)
    } catch {
      /* response had no JSON body */
    }
    throw new Error(detail)
  }
  if (response.status === 204) return null
  return response.json()
}

export const api = {
  health: () => request('/health'),
  config: () => request('/config'),
  sources: () => request('/sources'),
  chat: (botId, query) =>
    request(`/chat/${botId}`, { method: 'POST', body: JSON.stringify({ query }) }),
  compare: (query) => request('/compare', { method: 'POST', body: JSON.stringify({ query }) }),
  evaluation: () => request('/evaluation/summary'),
  interactions: (limit = 25) => request(`/evaluation/interactions?limit=${limit}`),
  judge: (payload) => request('/evaluation/judgments', { method: 'POST', body: JSON.stringify(payload) }),
  clearEvaluation: () => request('/evaluation', { method: 'DELETE' }),
  benchmark: (queries) =>
    request('/evaluation/benchmark', { method: 'POST', body: JSON.stringify({ queries }) }),
}

export const BOTS = {
  'rule-based': {
    id: 'rule_based',
    path: 'rule-based',
    name: 'MunGPT Rule-Based',
    short: 'Rule-Based',
    algorithm: 'Rule-Based Expert System',
    technique: 'Decision tree + explicit clinical rules',
    tagline: 'Deterministic triage you can audit, rule by rule.',
    color: 'var(--accent)',
    accentClass: 'text-[color:var(--accent)]',
    loading: 'Evaluating symptom patterns…',
    starters: [
      'I have had a cough, sore throat and runny nose for three days.',
      'Burning when I pee and needing to go often since yesterday.',
      'Headache with nausea and sensitivity to light.',
    ],
    description:
      'Extracts symptom concepts, honours negation, then walks a documented decision tree before any text is written.',
  },
  nlp: {
    id: 'nlp',
    path: 'nlp',
    name: 'MunGPT NLP',
    short: 'NLP',
    algorithm: 'TF-IDF + Cosine Similarity',
    technique: 'Bag-of-words retrieval ranking',
    tagline: 'Statistical retrieval with visible similarity scores.',
    color: 'var(--teal)',
    accentClass: 'text-[color:var(--teal)]',
    loading: 'Analysing and ranking medical references…',
    starters: [
      'What is type 2 diabetes?',
      'Information about asthma in adults.',
      'What does the literature say about migraines?',
    ],
    description:
      'Vectorises your wording and every retrieved document, then ranks documents by cosine similarity — no semantics, only shared vocabulary.',
  },
  semantic: {
    id: 'semantic',
    path: 'semantic',
    name: 'MunGPT Semantic',
    short: 'Semantic',
    algorithm: 'Sentence Embeddings + RAG',
    technique: 'Dense embeddings, semantic search, grounded generation',
    tagline: 'Meaning-aware retrieval with grounded generation.',
    color: 'var(--violet)',
    accentClass: 'text-[color:var(--violet)]',
    loading: 'Retrieving relevant medical context…',
    starters: [
      'Explain how high blood pressure affects the heart.',
      'I keep waking up with a dry cough — what could be involved?',
      'What is known about iron deficiency anaemia?',
    ],
    description:
      'Embeds query and documents into a shared vector space, selects the most relevant context, and answers only from it.',
  },
}

export const BOT_LIST = Object.values(BOTS)

export function urgencyMeta(urgency) {
  switch (urgency) {
    case 'emergency':
      return { label: 'Emergency', color: 'var(--danger)', bg: 'rgba(239,68,68,0.12)' }
    case 'urgent':
      return { label: 'Urgent', color: 'var(--warn)', bg: 'rgba(245,158,11,0.12)' }
    case 'insufficient_information':
      return { label: 'More info needed', color: 'var(--muted)', bg: 'rgba(148,163,184,0.12)' }
    default:
      return { label: 'Non-emergency', color: 'var(--ok)', bg: 'rgba(34,197,94,0.12)' }
  }
}

export function statusMeta(status) {
  switch (status) {
    case 'connected':
      return { label: 'Connected', color: 'var(--ok)' }
    case 'degraded':
      return { label: 'Degraded', color: 'var(--warn)' }
    case 'unavailable':
      return { label: 'Unavailable', color: 'var(--danger)' }
    default:
      return { label: 'Not configured', color: 'var(--muted)' }
  }
}

export function formatMs(value) {
  if (value === null || value === undefined) return '—'
  if (value < 1000) return `${Math.round(value)} ms`
  return `${(value / 1000).toFixed(2)} s`
}

export function formatTime(iso) {
  if (!iso) return ''
  try {
    return new Date(iso).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
  } catch {
    return ''
  }
}
