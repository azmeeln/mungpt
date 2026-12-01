import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  Activity, ArrowRight, ArrowUpRight, BarChart3, Bot, Clock, Database, GitCompareArrows,
  Layers, RefreshCw, ShieldCheck, Sparkles, Workflow, Braces, AlertTriangle,
} from 'lucide-react'
import { api, BOT_LIST, formatMs, urgencyMeta, statusMeta } from '../lib/api.js'
import { EmptyState, ErrorState, SafetyNotice, SectionTitle, Skeleton, StatCard } from '../components/ui.jsx'

function BotCard({ bot, index }) {
  return (
    <Link
      to={`/app/chat/${bot.path}`}
      className="card bot-card p-5 group relative overflow-hidden"
      style={{
        ['--bot']: bot.color,
        backgroundImage: `linear-gradient(180deg, color-mix(in srgb, ${bot.color} 7%, transparent), transparent 60%)`,
      }}
    >
      <div className="absolute inset-x-0 top-0 h-px" style={{ background: `linear-gradient(90deg, transparent, ${bot.color}, transparent)` }} />
      <div className="flex items-start justify-between">
        <div className="h-10 w-10 rounded-xl grid place-items-center" style={{ background: `color-mix(in srgb, ${bot.color} 16%, transparent)`, color: bot.color }}>
          {index === 0 ? <Workflow size={18} /> : index === 1 ? <Braces size={18} /> : <Layers size={18} />}
        </div>
        <ArrowUpRight size={16} className="opacity-40 group-hover:opacity-100 transition-opacity" />
      </div>
      <h3 className="font-semibold mt-4">{bot.name}</h3>
      <p className="text-[0.72rem] mt-0.5" style={{ color: bot.color }}>{bot.algorithm}</p>
      <p className="text-[0.78rem] muted leading-relaxed mt-2.5 line-clamp-2">{bot.tagline}</p>
      <div className="mt-4 flex items-center gap-1.5 text-[0.74rem] font-medium" style={{ color: bot.color }}>
        Open chat <ArrowRight size={13} />
      </div>
    </Link>
  )
}

export default function Dashboard() {
  const [health, setHealth] = useState(null)
  const [sources, setSources] = useState(null)
  const [evaluation, setEvaluation] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  const load = async () => {
    setLoading(true)
    setError(null)
    const results = await Promise.allSettled([api.health(), api.sources(), api.evaluation()])
    if (results[0].status === 'fulfilled') setHealth(results[0].value)
    if (results[1].status === 'fulfilled') setSources(results[1].value)
    if (results[2].status === 'fulfilled') setEvaluation(results[2].value)
    const failure = results.find((result) => result.status === 'rejected')
    if (failure) setError(failure.reason.message)
    setLoading(false)
  }

  useEffect(() => {
    load()
  }, [])

  const connected = sources?.sources?.filter((source) => source.status === 'connected').length ?? 0
  const totalSources = sources?.sources?.length ?? 0
  const totalInteractions = evaluation?.total_interactions ?? 0
  const recent = evaluation?.evaluations?.slice(0, 5) ?? []

  return (
    <div className="px-4 sm:px-6 py-6 max-w-[1180px] mx-auto space-y-8">
      {/* Welcome */}
      <div className="relative card overflow-hidden p-6 sm:p-7">
        <div className="absolute inset-0 grid-bg opacity-30" />
        <div className="absolute -right-10 -top-16 h-56 w-56 rounded-full blur-3xl" style={{ background: 'radial-gradient(circle, rgba(37,99,235,.30), transparent 70%)' }} />
        <div className="relative flex flex-wrap items-start justify-between gap-6">
          <div className="max-w-2xl">
            <div className="flex items-center gap-2 mb-2">
              <Sparkles size={13} style={{ color: 'var(--teal)' }} />
              <span className="eyebrow">Research workspace</span>
            </div>
            <h2 className="display text-[1.7rem] sm:text-[2rem]">Welcome to MunGPT.</h2>
            <p className="muted text-sm mt-2 leading-relaxed max-w-xl">
              Three independent healthcare chatbots, one shared safety engine, and a measurement layer
              that only reports what actually happened. Start with a chatbot or run a side-by-side
              comparison.
            </p>
            <div className="flex flex-wrap gap-2.5 mt-5">
              <Link to="/app/compare" className="btn btn-primary !py-2">
                <GitCompareArrows size={14} /> Run comparison
              </Link>
              <Link to="/app/analytics" className="btn btn-ghost !py-2">
                <BarChart3 size={14} /> Research analytics
              </Link>
            </div>
          </div>
          <div className="flex items-center gap-4 rounded-xl border p-3.5" style={{ borderColor: 'var(--border)', background: 'color-mix(in srgb, var(--card-2) 70%, transparent)' }}>
            <div>
              <p className="text-[0.66rem] uppercase tracking-[0.12em] muted">Backend</p>
              <p className="text-sm font-medium flex items-center gap-1.5 mt-1">
                <span className="h-1.5 w-1.5 rounded-full" style={{ background: health?.status === 'ok' ? 'var(--ok)' : 'var(--danger)' }} />
                {health?.status === 'ok' ? 'Online' : loading ? 'Checking…' : 'Offline'}
              </p>
            </div>
            <div className="h-8 w-px" style={{ background: 'var(--border)' }} />
            <div>
              <p className="text-[0.66rem] uppercase tracking-[0.12em] muted">Embeddings</p>
              <p className="text-sm font-medium mt-1">{health?.embedding_model ? 'Loaded' : '—'}</p>
            </div>
            <div className="h-8 w-px" style={{ background: 'var(--border)' }} />
            <div>
              <p className="text-[0.66rem] uppercase tracking-[0.12em] muted">LLM</p>
              <p className="text-sm font-medium mt-1">{health?.llm_configured ? 'Configured' : 'Not configured'}</p>
            </div>
          </div>
        </div>
      </div>

      {error && <ErrorState message={error} onRetry={load} />}

      {/* Chatbots */}
      <section>
        <SectionTitle
          eyebrow="Chatbots"
          title="Choose an algorithm"
          subtitle="Each chatbot retrieves through the same integration layer and passes through the same safety engine."
          action={
            <button className="btn btn-ghost !py-1.5 text-xs" onClick={load}>
              <RefreshCw size={13} className={loading ? 'animate-spin' : ''} /> Refresh
            </button>
          }
        />
        <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {BOT_LIST.map((bot, index) => (
            <BotCard key={bot.id} bot={bot} index={index} />
          ))}
        </div>
      </section>

      <div className="grid lg:grid-cols-[1.35fr_1fr] gap-6">
        {/* API status */}
        <section className="card p-5">
          <div className="flex items-center justify-between mb-4">
            <div className="flex items-center gap-2">
              <Database size={16} style={{ color: 'var(--teal)' }} />
              <h3 className="font-medium">API connectivity</h3>
            </div>
            <Link to="/app/sources" className="text-[0.74rem] inline-flex items-center gap-1" style={{ color: 'var(--teal)' }}>
              Details <ArrowUpRight size={12} />
            </Link>
          </div>
          {loading && !sources ? (
            <div className="space-y-2.5">
              {[0, 1, 2, 3, 4].map((row) => <Skeleton key={row} height={34} />)}
            </div>
          ) : sources ? (
            <>
              <div className="flex items-center gap-3 mb-4 text-xs muted">
                <span className="pill" style={{ color: 'var(--ok)' }}>
                  <ShieldCheck size={11} /> {connected}/{totalSources} connected
                </span>
                <span>Checked {new Date(sources.checked_at).toLocaleTimeString()}</span>
              </div>
              <div className="space-y-1.5">
                {sources.sources.map((source) => {
                  const meta = statusMeta(source.status)
                  return (
                    <div key={source.key} className="flex items-center gap-3 rounded-lg px-2.5 py-2" style={{ background: 'color-mix(in srgb, var(--card-2) 55%, transparent)' }}>
                      <span className="h-1.5 w-1.5 rounded-full shrink-0" style={{ background: meta.color, boxShadow: `0 0 8px ${meta.color}` }} />
                      <span className="text-[0.8rem] truncate flex-1">{source.name}</span>
                      <span className="text-[0.7rem] mono shrink-0" style={{ color: meta.color }}>{meta.label}</span>
                    </div>
                  )
                })}
              </div>
            </>
          ) : (
            <EmptyState title="Source status unavailable" body="The backend health check did not return a response." />
          )}
        </section>

        {/* Research stats */}
        <section className="space-y-4">
          <div className="grid grid-cols-2 gap-4">
            <StatCard label="Interactions" value={totalInteractions} hint="Recorded executions in this database" icon={Activity} />
            <StatCard label="Algorithms" value="3" hint="Independent implementations" icon={Bot} accent="var(--accent)" />
            <StatCard
              label="Avg latency"
              value={evaluation?.latency?.avg_processing_ms ? formatMs(evaluation.latency.avg_processing_ms) : '—'}
              hint="End-to-end processing time"
              icon={Clock}
              accent="var(--violet)"
            />
            <StatCard
              label="Escalations"
              value={evaluation?.safety?.emergency_escalations ?? 0}
              hint="Emergency classifications recorded"
              icon={AlertTriangle}
              accent="var(--danger)"
            />
          </div>
          <div className="card p-5">
            <div className="flex items-center justify-between mb-3">
              <h3 className="font-medium">Algorithm preview</h3>
              <Link to="/app/analytics" className="text-[0.74rem]" style={{ color: 'var(--teal)' }}>Analytics</Link>
            </div>
            {evaluation?.by_algorithm?.length ? (
              <div className="space-y-2">
                {evaluation.by_algorithm.map((row) => {
                  const bot = BOT_LIST.find((item) => item.id === row.chatbot_id)
                  return (
                    <div key={row.chatbot_id} className="flex items-center gap-3 text-[0.78rem]">
                      <span className="w-24 truncate">{bot?.short ?? row.chatbot_id}</span>
                      <div className="flex-1 h-1.5 rounded-full overflow-hidden" style={{ background: 'var(--border)' }}>
                        <div
                          className="h-full rounded-full"
                          style={{
                            width: `${Math.min(100, (row.avg_processing_ms / Math.max(1, ...evaluation.by_algorithm.map((x) => x.avg_processing_ms))) * 100)}%`,
                            background: bot?.color ?? 'var(--teal)',
                          }}
                        />
                      </div>
                      <span className="mono text-[0.7rem] muted w-16 text-right">{formatMs(row.avg_processing_ms)}</span>
                    </div>
                  )
                })}
              </div>
            ) : (
              <EmptyState
                title="No evaluation records yet."
                body="Run a comparison or chat with any algorithm; latency and retrieval counts will appear here."
                action={<Link to="/app/compare" className="btn btn-primary !py-2 text-xs">Run first comparison</Link>}
              />
            )}
          </div>
        </section>
      </div>

      {/* Recent interactions */}
      <section className="card p-5">
        <SectionTitle
          eyebrow="Session history"
          title="Recent interactions"
          subtitle="Query text is not persisted by default; identifiers, latency and safety classification are."
          action={<Link to="/app/analytics" className="btn btn-ghost !py-1.5 text-xs">View all <ArrowRight size={12} /></Link>}
        />
        {recent.length ? (
          <div className="overflow-x-auto scroll-thin">
            <table className="w-full text-[0.8rem]">
              <thead className="text-left" style={{ color: 'var(--muted)' }}>
                <tr>
                  <th className="py-2 pr-4 font-medium">ID</th>
                  <th className="py-2 pr-4 font-medium">Algorithm</th>
                  <th className="py-2 pr-4 font-medium">URGENCY</th>
                  <th className="py-2 pr-4 font-medium">Docs</th>
                  <th className="py-2 pr-4 font-medium">Processing</th>
                  <th className="py-2 font-medium">Time</th>
                </tr>
              </thead>
              <tbody>
                {recent.map((row) => {
                  const meta = urgencyMeta(row.urgency)
                  const bot = BOT_LIST.find((item) => item.id === row.chatbot_id)
                  return (
                    <tr key={row.id} className="border-t" style={{ borderColor: 'var(--border)' }}>
                      <td className="py-2.5 pr-4 mono">#{row.id}</td>
                      <td className="py-2.5 pr-4">
                        <span className="inline-flex items-center gap-1.5">
                          <span className="h-1.5 w-1.5 rounded-full" style={{ background: bot?.color ?? 'var(--muted)' }} />
                          {bot?.short ?? row.chatbot_id}
                        </span>
                      </td>
                      <td className="py-2.5 pr-4">
                        <span className="pill" style={{ color: meta.color, background: meta.bg }}>{meta.label}</span>
                      </td>
                      <td className="py-2.5 pr-4 mono">{row.retrieved_documents}</td>
                      <td className="py-2.5 pr-4 mono">{formatMs(row.processing_time_ms)}</td>
                      <td className="py-2.5 muted text-[0.72rem]">{new Date(row.created_at).toLocaleString()}</td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        ) : (
          <EmptyState
            title="No interactions recorded yet."
            body="Nothing is displayed until a real request has been executed and stored. Start a chat to populate the evaluation store."
            action={<Link to="/app/chat/rule-based" className="btn btn-primary !py-2 text-xs">Open a chatbot</Link>}
          />
        )}
      </section>

      <SafetyNotice />
    </div>
  )
}
