import { useEffect, useState } from 'react'
import {
  AlertTriangle, Database, KeyRound, Lock, Palette, ShieldCheck, Trash2, Cpu,
} from 'lucide-react'
import { api } from '../lib/api.js'
import { ErrorState, MetricRow, SectionTitle } from '../components/ui.jsx'

export default function Settings() {
  const [config, setConfig] = useState(null)
  const [error, setError] = useState(null)
  const [confirming, setConfirming] = useState(false)
  const [clearing, setClearing] = useState(false)
  const [notice, setNotice] = useState(null)

  const load = async () => {
    try {
      setConfig(await api.config())
    } catch (err) {
      setError(err.message)
    }
  }

  useEffect(() => {
    load()
  }, [])

  const clearData = async () => {
    setClearing(true)
    try {
      await api.clearEvaluation()
      setNotice('Evaluation records cleared. New measurements will start from an empty store.')
      setConfirming(false)
    } catch (err) {
      setNotice(`Could not clear records: ${err.message}`)
    } finally {
      setClearing(false)
    }
  }

  return (
    <div className="px-4 sm:px-6 py-6 max-w-[980px] mx-auto space-y-6">
      {error && <ErrorState message={error} onRetry={load} />}

      <section className="card p-5">
        <SectionTitle eyebrow="Configuration" title="Runtime status" subtitle="Exposed from the backend configuration endpoint; secrets never leave the server." />
        {config ? (
          <div className="space-y-1">
            <MetricRow label="Application" value={`${config.app_name} v${config.version}`} />
            <MetricRow label="Environment" value={config.environment} />
            <MetricRow label="Embedding model" value={config.embedding_model} mono />
            <MetricRow label="Retrieval limit" value={config.retrieval_limit} mono />
            <MetricRow label="Semantic top-k" value={config.semantic_top_k} mono />
            <MetricRow label="Emergency number" value={`${config.emergency.number} (${config.emergency.region})`} />
            <MetricRow
              label="LLM generation"
              value={config.llm.configured ? `${config.llm.provider} · ${config.llm.model}` : 'Not configured — retrieval-only fallback'}
            />
            <MetricRow
              label="Conversation persistence"
              value={config.privacy.persist_conversations ? 'Enabled (query text stored)' : 'Disabled (query text not stored)'}
            />
          </div>
        ) : (
          <p className="text-sm muted">Loading configuration…</p>
        )}
        <div className="mt-4 rounded-xl border p-3.5 flex gap-2.5" style={{ borderColor: 'var(--border)' }}>
          <KeyRound size={14} className="mt-0.5 shrink-0" style={{ color: 'var(--warn)' }} />
          <p className="text-[0.74rem] muted leading-relaxed">
            API keys are read from environment variables only. To enable generative answers for the
            semantic chatbot, set <code className="mono">MUNGPT_LLM_API_KEY</code> in the backend
            environment and restart. Until then the chatbot returns clearly labelled retrieval-only
            summaries.
          </p>
        </div>
      </section>

      <section className="card p-5">
        <SectionTitle eyebrow="Privacy" title="Session data" subtitle="Health conversations are not stored by default; evaluation metrics are." />
        <div className="grid sm:grid-cols-3 gap-3">
          {[
            { icon: Lock, title: 'No API keys client-side', note: 'All provider calls happen server-side.' },
            { icon: Database, title: 'Metrics only', note: 'Latency, document ids and urgency are stored for research.' },
            { icon: ShieldCheck, title: 'Clear on demand', note: 'You can wipe the evaluation store at any time.' },
          ].map((item) => (
            <div key={item.title} className="rounded-xl border p-3.5" style={{ borderColor: 'var(--border)' }}>
              <item.icon size={14} style={{ color: 'var(--teal)' }} />
              <p className="text-[0.8rem] font-medium mt-2">{item.title}</p>
              <p className="text-[0.72rem] muted mt-1 leading-relaxed">{item.note}</p>
            </div>
          ))}
        </div>

        <div className="mt-5 pt-4 border-t" style={{ borderColor: 'var(--border)' }}>
          {config?.allow_data_reset ? (
            !confirming ? (
              <button className="btn btn-ghost !py-2 text-xs" onClick={() => setConfirming(true)}>
                <Trash2 size={13} /> Clear evaluation records
              </button>
            ) : (
              <div className="rounded-xl border p-3.5" style={{ borderColor: 'rgba(239,68,68,.35)', background: 'rgba(239,68,68,.06)' }}>
                <p className="text-xs flex items-start gap-2">
                  <AlertTriangle size={14} style={{ color: 'var(--danger)' }} className="mt-0.5 shrink-0" />
                  This permanently deletes all recorded interactions and relevance judgments. Charts will
                  return to an empty state.
                </p>
                <div className="flex gap-2 mt-3">
                  <button className="btn btn-primary !py-1.5 text-xs" onClick={clearData} disabled={clearing}>
                    {clearing ? 'Clearing…' : 'Yes, delete records'}
                  </button>
                  <button className="btn btn-ghost !py-1.5 text-xs" onClick={() => setConfirming(false)}>Cancel</button>
                </div>
              </div>
            )
          ) : (
            <p className="text-[0.74rem] muted flex items-start gap-2">
              <Lock size={13} className="mt-0.5 shrink-0" />
              Evaluation data reset is disabled on this deployment. Records are read-only for visitors;
              an operator can enable it with <code className="mono">MUNGPT_ALLOW_DATA_RESET=true</code>.
            </p>
          )}
          {notice && <p className="text-[0.74rem] muted mt-3">{notice}</p>}
        </div>
      </section>

      <section className="card p-5">
        <SectionTitle eyebrow="About" title="MunGPT" subtitle="Intelligent Healthcare. Powered by AI." />
        <div className="grid sm:grid-cols-2 gap-4 text-[0.78rem] muted leading-relaxed">
          <div>
            <p className="font-medium mb-1" style={{ color: 'var(--text)' }}>Purpose</p>
            <p>
              An academic research prototype comparing three healthcare NLU strategies under identical
              retrieval and safety conditions. It is not a clinical tool, not a diagnostic device, and
              not a substitute for professional assessment.
            </p>
          </div>
          <div>
            <p className="font-medium mb-1" style={{ color: 'var(--text)' }}>Safety posture</p>
            <p>
              Emergency red flags escalate before algorithm output. No dosages, no diagnosis claims, no
              reassurance when warning signs are present. Sources are cited; failed providers are
              reported rather than hidden.
            </p>
          </div>
        </div>
        <div className="flex flex-wrap gap-2 mt-4">
          {['React + Vite', 'FastAPI', 'scikit-learn', 'fastembed', 'SQLite', 'MedlinePlus', 'openFDA', 'PubMed'].map((tag) => (
            <span key={tag} className="pill">{tag}</span>
          ))}
        </div>
        <div className="mt-4 flex items-center gap-2 text-[0.7rem] muted">
          <Cpu size={12} /> Embeddings and LLM inference are configurable; no model is presented as medically validated.
        </div>
      </section>

      <div className="flex items-center gap-2 text-[0.7rem] muted">
        <Palette size={12} /> Tokens, the photographic backdrop and the DNA artwork are
        shared across every page; charts and cards inherit the same palette.
      </div>
    </div>
  )
}
