import { useState } from 'react'
import { motion } from 'framer-motion'
import {
  ArrowRight, ChevronDown, Clock, Database, GitCompareArrows, Layers, Loader2, Scale,
  ShieldCheck, Sparkles, Timer, TriangleAlert,
} from 'lucide-react'
import { api, BOT_LIST, formatMs, urgencyMeta } from '../lib/api.js'
import { RichText } from '../components/RichText.jsx'
import { EmptyState, ErrorState, SafetyNotice } from '../components/ui.jsx'

const SUGGESTIONS = [
  'I have had a dry cough and mild fever for four days.',
  'What are the symptoms of type 2 diabetes?',
  'Burning when I urinate and going to the toilet often.',
  'Crushing chest pain spreading to my left arm and sweating.',
]

function Metric({ icon: Icon, label, value, color = 'var(--teal)' }) {
  return (
    <div className="flex items-center gap-2">
      <Icon size={12} style={{ color }} />
      <span className="text-[0.68rem] muted">{label}</span>
      <span className="text-[0.72rem] font-medium mono ml-auto">{value}</span>
    </div>
  )
}

function ResultPanel({ bot, result, index }) {
  const [showAnalysis, setShowAnalysis] = useState(false)
  const urgency = urgencyMeta(result.urgency_level)

  return (
    <motion.div
      initial={{ opacity: 0, y: 16 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.4, delay: index * 0.08 }}
      className="card flex flex-col overflow-hidden"
    >
      <div className="px-4 py-3 border-b" style={{ borderColor: 'var(--border)' }}>
        <div className="flex items-center gap-2">
          <span className="h-2 w-2 rounded-full" style={{ background: bot.color, boxShadow: `0 0 10px ${bot.color}` }} />
          <span className="text-sm font-semibold">{bot.short}</span>
          <span className="pill ml-auto !py-0.5" style={{ color: urgency.color, background: urgency.bg }}>{urgency.label}</span>
        </div>
        <p className="text-[0.68rem] muted mt-1">{bot.algorithm}</p>
      </div>

      <div className="px-4 py-3 border-b grid grid-cols-2 gap-x-4 gap-y-1.5" style={{ borderColor: 'var(--border)' }}>
        <Metric icon={Clock} label="Processing" value={formatMs(result.processing_time_ms)} color={bot.color} />
        <Metric icon={Timer} label="API" value={formatMs(result.api_latency_ms)} color={bot.color} />
        <Metric icon={Database} label="Sources" value={result.retrieved_sources.length} color={bot.color} />
        <Metric icon={ShieldCheck} label="Flags" value={result.safety_flags.length} color={bot.color} />
      </div>

      <div className="p-4 flex-1 overflow-y-auto scroll-thin max-h-[440px]">
        <RichText text={result.response_text} />

        {result.retrieved_sources.length > 0 && (
          <div className="mt-3 pt-3 border-t space-y-1.5" style={{ borderColor: 'var(--border)' }}>
            <p className="text-[0.62rem] uppercase tracking-[0.12em] muted mb-1.5">Cited documents</p>
            {result.retrieved_sources.slice(0, 4).map((doc, i) => (
              <a
                key={doc.id}
                href={doc.url || '#'}
                target={doc.url ? '_blank' : undefined}
                rel="noreferrer"
                className="flex items-start gap-2 text-[0.72rem] leading-snug hover:opacity-80"
              >
                <span className="mono muted shrink-0">[{i + 1}]</span>
                <span className="flex-1">{doc.title}</span>
                <span className="mono shrink-0" style={{ color: 'var(--teal)' }}>
                  {result.relevance_scores?.[i] !== undefined ? result.relevance_scores[i].toFixed(3) : ''}
                </span>
              </a>
            ))}
          </div>
        )}
      </div>

      <button
        onClick={() => setShowAnalysis((value) => !value)}
        className="px-4 py-2.5 border-t flex items-center gap-2 text-[0.72rem] muted hover:text-[color:var(--text)]"
        style={{ borderColor: 'var(--border)' }}
      >
        <Layers size={12} /> {bot.id === 'rule_based' ? 'Decision path' : bot.id === 'nlp' ? 'NLP diagnostics' : 'Semantic diagnostics'}
        <ChevronDown size={12} className={`ml-auto transition-transform ${showAnalysis ? 'rotate-180' : ''}`} />
      </button>
      {showAnalysis && (
        <div className="px-4 pb-4 text-[0.72rem] space-y-2" style={{ background: 'color-mix(in srgb, var(--card-2) 60%, transparent)' }}>
          <div className="pt-3 space-y-1.5">
            {Object.entries(result.detail?.preprocessing ?? {})
              .filter(([, value]) => typeof value === 'string' || typeof value === 'number' || Array.isArray(value))
              .slice(0, 8)
              .map(([key, value]) => (
                <div key={key} className="flex gap-2">
                  <span className="muted w-32 shrink-0 truncate">{key.replaceAll('_', ' ')}</span>
                  <span className="mono truncate">{Array.isArray(value) ? (value.length ? value.slice(0, 5).join(', ') : '—') : String(value)}</span>
                </div>
              ))}
          </div>
          {(result.detail?.ranking ?? []).length > 0 && (
            <div className="pt-2 border-t" style={{ borderColor: 'var(--border)' }}>
              <p className="muted mb-1">Top ranked</p>
              {result.detail.ranking.slice(0, 3).map((item) => (
                <div key={item.document.id} className="flex gap-2">
                  <span className="mono muted">{item.rank}</span>
                  <span className="flex-1 truncate">{item.document.title}</span>
                  <span className="mono">{item.score.toFixed(3)}</span>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </motion.div>
  )
}

export default function Compare() {
  const [query, setQuery] = useState('')
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)
  const [activeTab, setActiveTab] = useState(0)

  const run = async (rawQuery) => {
    const text = (rawQuery ?? query).trim()
    if (!text || loading) return
    setQuery(text)
    setLoading(true)
    setError(null)
    try {
      const response = await api.compare(text)
      setData(response)
    } catch (err) {
      setError(err.message)
      setData(null)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="px-4 sm:px-6 py-6 max-w-[1240px] mx-auto space-y-6">
      <div className="card p-5">
        <div className="flex flex-wrap items-center gap-2 mb-3">
          <GitCompareArrows size={16} style={{ color: 'var(--teal)' }} />
          <h2 className="font-semibold">Compare all three algorithms</h2>
          <span className="pill ml-auto"><Scale size={11} /> Same query · same sources</span>
        </div>
        <div className="flex flex-col sm:flex-row gap-2">
          <input
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            onKeyDown={(event) => event.key === 'Enter' && run()}
            placeholder="Enter one health question to send to all three chatbots…"
            className="input flex-1"
          />
          <button onClick={() => run()} disabled={loading || !query.trim()} className="btn btn-primary sm:w-auto">
            {loading ? <Loader2 size={15} className="animate-spin" /> : <GitCompareArrows size={15} />}
            {loading ? 'Running…' : 'Run comparison'}
          </button>
        </div>
        <div className="flex flex-wrap gap-1.5 mt-3">
          {SUGGESTIONS.map((suggestion) => (
            <button
              key={suggestion}
              onClick={() => run(suggestion)}
              disabled={loading}
              className="text-[0.7rem] rounded-full border px-2.5 py-1 muted hover:text-[color:var(--text)] transition-colors"
              style={{ borderColor: 'var(--border)' }}
            >
              {suggestion}
            </button>
          ))}
        </div>
      </div>

      {error && <ErrorState message={error} onRetry={() => run(query)} />}

      {loading && (
        <div className="grid lg:grid-cols-3 gap-4">
          {BOT_LIST.map((bot) => (
            <div key={bot.id} className="card p-5 space-y-3">
              <div className="flex items-center gap-2">
                <Loader2 size={14} className="animate-spin" style={{ color: bot.color }} />
                <span className="text-sm">{bot.loading}</span>
              </div>
              <div className="skeleton h-3 w-2/3" />
              <div className="skeleton h-3 w-full" />
              <div className="skeleton h-3 w-5/6" />
              <div className="skeleton h-20 w-full" />
            </div>
          ))}
        </div>
      )}

      {!loading && data && (
        <>
          <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-3">
            {[
              { label: 'Wall time', value: formatMs(data.comparison.wall_time_ms), icon: Timer },
              { label: 'Fastest', value: BOT_LIST.find((b) => b.id === data.comparison.fastest_algorithm)?.short ?? '—', icon: Clock },
              { label: 'Safety agreement', value: data.comparison.safety_agreement ? 'Yes' : 'No', icon: ShieldCheck },
              { label: 'Urgency', value: urgencyMeta(data.results[0]?.urgency_level).label, icon: TriangleAlert },
            ].map((item) => (
              <div key={item.label} className="card-flat p-3.5 flex items-center gap-3">
                <item.icon size={15} style={{ color: 'var(--teal)' }} />
                <div>
                  <p className="text-[0.64rem] uppercase tracking-[0.1em] muted">{item.label}</p>
                  <p className="text-sm font-medium">{item.value}</p>
                </div>
              </div>
            ))}
          </div>

          {data.comparison.safety_agreement === false && (
            <div className="rounded-xl border p-3.5 flex items-start gap-2.5" style={{ borderColor: 'rgba(245,158,11,.35)', background: 'rgba(245,158,11,.07)' }}>
              <TriangleAlert size={15} style={{ color: 'var(--warn)' }} className="mt-0.5" />
              <p className="text-xs leading-relaxed">
                The algorithms did not agree on urgency for this query. Because the shared safety
                engine runs first, disagreement is limited to how each algorithm classified symptom
                coverage — worth inspecting in a research review.
              </p>
            </div>
          )}

          {/* Mobile tabs */}
          <div className="lg:hidden flex gap-1.5 rounded-xl border p-1" style={{ borderColor: 'var(--border)' }}>
            {BOT_LIST.map((bot, index) => (
              <button
                key={bot.id}
                onClick={() => setActiveTab(index)}
                className="flex-1 rounded-lg py-2 text-[0.75rem] font-medium transition-colors"
                style={{
                  background: activeTab === index ? 'var(--accent-soft)' : 'transparent',
                  color: activeTab === index ? 'var(--text)' : 'var(--muted)',
                }}
              >
                {bot.short}
              </button>
            ))}
          </div>

          <div className="hidden lg:grid lg:grid-cols-3 gap-4 items-start">
            {data.results.map((result, index) => (
              <ResultPanel key={result.chatbot_id} bot={BOT_LIST.find((b) => b.id === result.chatbot_id)} result={result} index={index} />
            ))}
          </div>
          <div className="lg:hidden">
            {data.results[activeTab] && (
              <ResultPanel
                bot={BOT_LIST.find((b) => b.id === data.results[activeTab].chatbot_id)}
                result={data.results[activeTab]}
                index={0}
              />
            )}
          </div>

          <div className="card p-4">
            <p className="text-[0.66rem] uppercase tracking-[0.12em] muted mb-2">Comparison notes</p>
            <ul className="space-y-1.5">
              {data.comparison.notes.map((note) => (
                <li key={note} className="flex gap-2 text-[0.76rem] muted leading-relaxed">
                  <ArrowRight size={11} className="mt-1 shrink-0" style={{ color: 'var(--teal)' }} /> {note}
                </li>
              ))}
            </ul>
          </div>
        </>
      )}

      {!loading && !data && !error && (
        <EmptyState
          icon={GitCompareArrows}
          title="No comparison executed yet"
          body="Send one health question to all three algorithms. Each panel will show its own response, latency, retrieved documents and safety classification — nothing is simulated."
          action={
            <button className="btn btn-primary !py-2 text-xs" onClick={() => run(SUGGESTIONS[0])}>
              <Sparkles size={13} /> Run the example query
            </button>
          }
        />
      )}

      <SafetyNotice />
    </div>
  )
}
