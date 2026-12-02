import { Fragment, useEffect, useMemo, useState } from 'react'
import {
  Bar, BarChart, CartesianGrid, Cell, Legend, Pie, PieChart, ResponsiveContainer, Tooltip,
  XAxis, YAxis,
} from 'recharts'
import {
  Activity, BarChart3, CheckCircle2, ClipboardCheck, Clock, Database, FlaskConical,
  Loader2, RefreshCw, ShieldAlert, Target,
} from 'lucide-react'
import { api, BOT_LIST, formatMs, urgencyMeta } from '../lib/api.js'
import { EmptyState, ErrorState, MetricRow, SectionTitle, Skeleton, StatCard } from '../components/ui.jsx'

const BENCHMARK_QUERIES = [
  'I have had a cough and sore throat for three days.',
  'What are the symptoms of type 2 diabetes?',
  'I have crushing chest pain and shortness of breath.',
]

function ChartTooltip({ active, payload, label }) {
  if (!active || !payload?.length) return null
  return (
    <div className="rounded-lg border px-3 py-2 text-xs" style={{ borderColor: 'var(--border)', background: 'var(--card)' }}>
      <p className="font-medium mb-1">{label}</p>
      {payload.map((entry, index) => (
        <p key={index} style={{ color: entry.color }}>
          {entry.name}: {typeof entry.value === 'number' ? formatMs(entry.value) : entry.value}
        </p>
      ))}
    </div>
  )
}

function OverlapMatrix({ overlap }) {
  const ids = ['rule_based', 'nlp', 'semantic']
  const label = (id) => BOT_LIST.find((bot) => bot.id === id)?.short ?? id
  const value = (a, b) => {
    if (a === b) return 1
    const pair = (overlap.pairs ?? []).find(
      (item) => (item.a === a && item.b === b) || (item.a === b && item.b === a),
    )
    return pair ? pair.jaccard : null
  }
  const samples = (a, b) => {
    const pair = (overlap.pairs ?? []).find(
      (item) => (item.a === a && item.b === b) || (item.a === b && item.b === a),
    )
    return pair ? pair.samples : 0
  }

  return (
    <div className="inline-grid" style={{ gridTemplateColumns: '88px repeat(3, 66px)', gap: 4 }}>
      <div />
      {ids.map((id) => (
        <div key={`h-${id}`} className="text-[0.66rem] uppercase tracking-[0.08em] text-center text-[color:var(--muted)]">
          {label(id)}
        </div>
      ))}
      {ids.map((row) => (
        <Fragment key={row}>
          <div className="text-[0.72rem] flex items-center text-[color:var(--muted)]">{label(row)}</div>
          {ids.map((col) => {
            const v = value(row, col)
            const isDiagonal = row === col
            return (
              <div
                key={`${row}-${col}`}
                title={
                  isDiagonal
                    ? 'Same algorithm'
                    : v === null
                      ? 'No query has run on both yet'
                      : `${(v * 100).toFixed(0)}% mean overlap over ${samples(row, col)} shared quer${samples(row, col) === 1 ? 'y' : 'ies'}`
                }
                className="h-[46px] rounded-md grid place-items-center text-[0.72rem] font-medium"
                style={{
                  background: isDiagonal
                    ? 'color-mix(in srgb, var(--border) 55%, var(--card))'
                    : v === null
                      ? 'var(--card-2)'
                      : `color-mix(in srgb, var(--accent) ${Math.round(18 + v * 58)}%, var(--card))`,
                  color: !isDiagonal && v !== null && v > 0.45 ? '#fff' : 'var(--text)',
                  border: '1px solid var(--border)',
                }}
              >
                {v === null ? '—' : v.toFixed(2)}
              </div>
            )
          })}
        </Fragment>
      ))}
    </div>
  )
}

export default function Analytics() {
  const [data, setData] = useState(null)
  const [interactions, setInteractions] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [benchmarking, setBenchmarking] = useState(false)
  const [judging, setJudging] = useState(null)
  const [judgmentDocs, setJudgmentDocs] = useState([])
  const [savingJudgment, setSavingJudgment] = useState(false)
  const [notice, setNotice] = useState(null)

  const load = async () => {
    setLoading(true)
    setError(null)
    try {
      const [summary, history] = await Promise.all([api.evaluation(), api.interactions(30)])
      setData(summary)
      setInteractions(history.interactions ?? [])
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load()
  }, [])

  const latencyData = useMemo(
    () =>
      (data?.by_algorithm ?? []).map((row) => ({
        name: BOT_LIST.find((bot) => bot.id === row.chatbot_id)?.short ?? row.chatbot_id,
        total: row.avg_processing_ms,
        api: row.avg_api_latency_ms,
        color: BOT_LIST.find((bot) => bot.id === row.chatbot_id)?.color ?? 'var(--teal)',
      })),
    [data],
  )

  const urgencyData = useMemo(
    () =>
      (data?.urgency_distribution ?? []).map((row) => ({
        name: urgencyMeta(row.urgency).label,
        value: row.count,
        color: urgencyMeta(row.urgency).color,
      })),
    [data],
  )

  const runBenchmark = async () => {
    setBenchmarking(true)
    setNotice(null)
    try {
      const result = await api.benchmark(BENCHMARK_QUERIES)
      setNotice(`Executed ${result.queries_run} queries × 3 algorithms. Measurements recorded.`)
      await load()
    } catch (err) {
      setNotice(`Benchmark failed: ${err.message}`)
    } finally {
      setBenchmarking(false)
    }
  }

  const openJudgment = (row) => {
    setJudging(row)
    setJudgmentDocs([])
  }

  const submitJudgment = async () => {
    if (!judging) return
    setSavingJudgment(true)
    try {
      await api.judge({
        interaction_id: judging.id,
        relevant_document_ids: judgmentDocs,
        graded_relevance: Object.fromEntries(judgmentDocs.map((id) => [id, 2])),
        evaluator: 'console-user',
      })
      setNotice(`Relevance judgment recorded for interaction #${judging.id}.`)
      setJudging(null)
      await load()
    } catch (err) {
      setNotice(`Could not save judgment: ${err.message}`)
    } finally {
      setSavingJudgment(false)
    }
  }

  if (error) {
    return (
      <div className="px-4 sm:px-6 py-6 max-w-[1180px] mx-auto">
        <ErrorState message={error} onRetry={load} />
      </div>
    )
  }

  return (
    <div className="px-4 sm:px-6 py-6 max-w-[1180px] mx-auto space-y-7">
      <div className="flex flex-wrap items-center gap-3">
        <div className="mr-auto">
          <h2 className="text-lg font-semibold tracking-tight">Measured, not simulated</h2>
          <p className="text-sm muted mt-0.5">Every number below comes from a real execution recorded in SQLite.</p>
        </div>
        <button className="btn btn-ghost !py-2 text-xs" onClick={load} disabled={loading}>
          <RefreshCw size={13} className={loading ? 'animate-spin' : ''} /> Refresh
        </button>
        <button className="btn btn-primary !py-2 text-xs" onClick={runBenchmark} disabled={benchmarking || loading}>
          {benchmarking ? <Loader2 size={13} className="animate-spin" /> : <FlaskConical size={13} />}
          {benchmarking ? 'Running benchmark…' : 'Run 3-query benchmark'}
        </button>
      </div>

      {notice && (
        <div className="rounded-xl border px-3.5 py-2.5 text-xs flex items-center gap-2" style={{ borderColor: 'rgba(20,184,166,.35)', background: 'rgba(20,184,166,.07)' }}>
          <CheckCircle2 size={13} style={{ color: 'var(--teal)' }} /> {notice}
        </div>
      )}

      <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-3">
        <StatCard label="Interactions" value={data?.total_interactions ?? 0} hint="Recorded executions" icon={Activity} />
        <StatCard
          label="Avg processing"
          value={data?.latency?.avg_processing_ms ? formatMs(data.latency.avg_processing_ms) : '—'}
          hint={`p95 ${data?.latency?.p95_processing_ms ? formatMs(data.latency.p95_processing_ms) : '—'}`}
          icon={Clock}
          accent="var(--accent)"
        />
        <StatCard
          label="Avg API latency"
          value={data?.latency?.avg_api_latency_ms ? formatMs(data.latency.avg_api_latency_ms) : '—'}
          hint="Shared retrieval layer"
          icon={Database}
          accent="var(--teal)"
        />
        <StatCard
          label="Emergency rate"
          value={data?.safety?.emergency_rate !== undefined ? `${(data.safety.emergency_rate * 100).toFixed(1)}%` : '—'}
          hint={`${data?.safety?.emergency_escalations ?? 0} escalations`}
          icon={ShieldAlert}
          accent="var(--danger)"
        />
      </div>

      {loading && !data ? (
        <div className="grid lg:grid-cols-2 gap-4">
          <Skeleton height={280} className="rounded-2xl" />
          <Skeleton height={280} className="rounded-2xl" />
        </div>
      ) : data?.total_interactions === 0 ? (
        <EmptyState
          icon={FlaskConical}
          title="No evaluation records available yet."
          body="Run the three-query benchmark or open a chatbot. Only real executions are stored — MunGPT will not prefill charts with illustrative numbers."
          action={
            <button className="btn btn-primary !py-2 text-xs" onClick={runBenchmark} disabled={benchmarking}>
              {benchmarking ? <Loader2 size={13} className="animate-spin" /> : <FlaskConical size={13} />} Run benchmark
            </button>
          }
        />
      ) : (
        <div className="grid lg:grid-cols-[1.25fr_1fr] gap-4">
          <section className="card p-5">
            <SectionTitle eyebrow="Latency" title="Average processing time by algorithm" subtitle="Wall-clock time measured per request after the shared safety assessment." />
            <div style={{ height: 260 }}>
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={latencyData} barGap={6}>
                  <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" vertical={false} />
                  <XAxis dataKey="name" stroke="var(--muted)" tick={{ fontSize: 11 }} axisLine={false} tickLine={false} />
                  <YAxis stroke="var(--muted)" tick={{ fontSize: 11 }} axisLine={false} tickLine={false} tickFormatter={(v) => `${Math.round(v)}`} />
                  <Tooltip content={<ChartTooltip />} />
                  <Bar dataKey="total" name="Total processing (ms)" fill="var(--accent)" radius={[6, 6, 0, 0]}>
                    {latencyData.map((entry) => <Cell key={entry.name} fill={entry.color} />)}
                  </Bar>
                  <Bar dataKey="api" name="API retrieval (ms)" radius={[6, 6, 0, 0]} fill="var(--border)" />
                </BarChart>
              </ResponsiveContainer>
            </div>
            <div className="flex flex-wrap items-center gap-3 mt-1 text-[0.68rem] text-[color:var(--muted)]">
              {latencyData.map((entry) => (
                <span key={entry.name} className="inline-flex items-center gap-1.5">
                  <span className="h-2 w-2 rounded-sm" style={{ background: entry.color }} />
                  {entry.name}
                </span>
              ))}
              <span className="inline-flex items-center gap-1.5">
                <span className="h-2 w-2 rounded-sm" style={{ background: 'var(--border)' }} />
                API retrieval
              </span>
            </div>
          </section>

          <section className="card p-5">
            <SectionTitle eyebrow="Safety" title="Urgency classification" subtitle="Distribution of recorded safety outcomes." />
            {urgencyData.length ? (
              <div style={{ height: 260 }}>
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie data={urgencyData} dataKey="value" nameKey="name" innerRadius={54} outerRadius={92} paddingAngle={3}>
                      {urgencyData.map((entry) => <Cell key={entry.name} fill={entry.color} />)}
                    </Pie>
                    <Tooltip content={<ChartTooltip />} />
                    <Legend wrapperStyle={{ fontSize: 11 }} />
                  </PieChart>
                </ResponsiveContainer>
              </div>
            ) : (
              <EmptyState title="No safety records" body="Safety classifications appear after the first recorded request." />
            )}
          </section>
        </div>
      )}

      {data?.total_interactions > 0 && (
        <div className="grid lg:grid-cols-[1fr_1fr] gap-4">
          <section className="card p-5">
            <SectionTitle eyebrow="Per algorithm" title="Operational comparison" />
            <div className="space-y-3">
              {data.by_algorithm.map((row) => {
                const bot = BOT_LIST.find((item) => item.id === row.chatbot_id)
                return (
                  <div key={row.chatbot_id} className="rounded-xl border p-3.5" style={{ borderColor: 'var(--border)' }}>
                    <div className="flex items-center gap-2 mb-2">
                      <span className="h-1.5 w-1.5 rounded-full" style={{ background: bot?.color }} />
                      <span className="text-sm font-medium">{bot?.short ?? row.chatbot_id}</span>
                      <span className="pill ml-auto !py-0.5">{row.interactions} runs</span>
                    </div>
                    <MetricRow label="Avg processing" value={formatMs(row.avg_processing_ms)} mono />
                    <MetricRow label="p95 processing" value={formatMs(row.p95_processing_ms)} mono />
                    <MetricRow label="Avg API latency" value={formatMs(row.avg_api_latency_ms)} mono />
                    <MetricRow label="Avg documents" value={row.avg_retrieved_documents} mono />
                  </div>
                )
              })}
            </div>
          </section>

          <section className="card p-5">
            <SectionTitle eyebrow="Retrieval quality" title="Human-judged metrics" subtitle="Precision@K, MRR and nDCG only exist once a person has labelled relevance." />
            {data.retrieval_metrics?.metrics_available ? (
              <div className="space-y-2">
                {data.retrieval_metrics.by_algorithm.map((row) => (
                  <div key={row.chatbot_id} className="rounded-xl border p-3.5 text-sm" style={{ borderColor: 'var(--border)' }}>
                    <p className="font-medium mb-2">{BOT_LIST.find((b) => b.id === row.chatbot_id)?.short ?? row.chatbot_id} <span className="muted text-xs">({row.samples} judged)</span></p>
                    <MetricRow label="Precision@K" value={row.precision_at_k} mono />
                    <MetricRow label="MRR" value={row.mrr} mono />
                    <MetricRow label="nDCG" value={row.ndcg} mono />
                  </div>
                ))}
              </div>
            ) : (
              <EmptyState
                icon={Target}
                title="No relevance judgments recorded."
                body="Select an interaction below and mark which retrieved documents are relevant. Metrics are computed from your judgments only — MunGPT never invents ground truth."
              />
            )}
            <p className="text-[0.66rem] muted mt-3 leading-relaxed">{data.retrieval_metrics?.note}</p>
          </section>
        </div>
      )}

      {data && (
      <section className="card p-5">
        <SectionTitle
          eyebrow="Evidence overlap"
          title="Do the algorithms read the same sources?"
          subtitle="Mean Jaccard index of the document IDs each pair of algorithms actually cited."
        />
        {(data.overlap?.pairs?.length ?? 0) > 0 ? (
          <div className="flex flex-wrap items-start gap-7">
            <OverlapMatrix overlap={data.overlap} />
            <div className="max-w-[40ch] space-y-2">
              <p className="text-sm">
                {data.overlap.comparable_queries} quer{data.overlap.comparable_queries === 1 ? 'y' : 'ies'} ran
                on at least two algorithms.
              </p>
              {data.overlap.strongest_pair && (
                <p className="text-[0.78rem] muted">
                  Highest overlap:{' '}
                  {BOT_LIST.find((b) => b.id === data.overlap.strongest_pair.a)?.short} vs{' '}
                  {BOT_LIST.find((b) => b.id === data.overlap.strongest_pair.b)?.short} —{' '}
                  {(data.overlap.strongest_pair.jaccard * 100).toFixed(0)}% over{' '}
                  {data.overlap.strongest_pair.samples} shared quer
                  {data.overlap.strongest_pair.samples === 1 ? 'y' : 'ies'}.
                </p>
              )}
              <p className="text-[0.66rem] muted leading-relaxed">{data.overlap.note}</p>
            </div>
          </div>
        ) : (
          <EmptyState
            icon={Target}
            title="Nothing to compare yet."
            body="Run one question through all three chatbots on the Compare page, then return here. Overlap is computed from the IDs they actually cited, never estimated."
          />
        )}
      </section>
      )}

      {interactions.length > 0 && (
        <section className="card p-5">
          <SectionTitle
            eyebrow="Evaluation history"
            title="Recorded interactions"
            subtitle="Select a run to record relevance judgments. Query text stays hidden when conversation persistence is disabled."
          />
          <div className="overflow-x-auto scroll-thin">
            <table className="w-full text-[0.8rem]">
              <thead className="text-left" style={{ color: 'var(--muted)' }}>
                <tr>
                  <th className="py-2 pr-3 font-medium">ID</th>
                  <th className="py-2 pr-3 font-medium">Algorithm</th>
                  <th className="py-2 pr-3 font-medium">Query</th>
                  <th className="py-2 pr-3 font-medium">Urgency</th>
                  <th className="py-2 pr-3 font-medium">Docs</th>
                  <th className="py-2 pr-3 font-medium">Time</th>
                  <th className="py-2 font-medium"></th>
                </tr>
              </thead>
              <tbody>
                {interactions.map((row) => {
                  const bot = BOT_LIST.find((item) => item.id === row.chatbot_id)
                  const meta = urgencyMeta(row.urgency)
                  return (
                    <tr key={row.id} className="border-t" style={{ borderColor: 'var(--border)' }}>
                      <td className="py-2 pr-3 mono">#{row.id}</td>
                      <td className="py-2 pr-3">
                        <span className="inline-flex items-center gap-1.5">
                          <span className="h-1.5 w-1.5 rounded-full" style={{ background: bot?.color }} />
                          {bot?.short ?? row.chatbot_id}
                        </span>
                      </td>
                      <td className="py-2 pr-3 max-w-[240px] truncate muted" title={row.query}>{row.query}</td>
                      <td className="py-2 pr-3">
                        <span className="pill !py-0.5" style={{ color: meta.color, background: meta.bg }}>{meta.label}</span>
                      </td>
                      <td className="py-2 pr-3 mono">{row.retrieved_documents}</td>
                      <td className="py-2 pr-3 mono">{formatMs(row.processing_time_ms)}</td>
                      <td className="py-2 text-right">
                        <button className="btn btn-ghost !py-1 !px-2 text-[0.7rem]" onClick={() => openJudgment(row)}>
                          <ClipboardCheck size={11} /> Judge
                        </button>
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        </section>
      )}

      {judging && (
        <div className="card p-5">
          <div className="flex items-start justify-between gap-3 mb-3">
            <div>
              <p className="text-sm font-semibold">Relevance judgment · interaction #{judging.id}</p>
              <p className="text-xs muted mt-0.5">
                Mark the retrieved documents you judge relevant to the query “{judging.query}”.
              </p>
            </div>
            <button className="btn btn-ghost !py-1.5 text-xs" onClick={() => setJudging(null)}>Cancel</button>
          </div>
          {judging.doc_ids.length ? (
            <div className="space-y-1.5 mb-3">
              {judging.doc_ids.map((id) => (
                <label key={id} className="flex items-center gap-2 rounded-lg border px-3 py-2 text-[0.76rem] cursor-pointer" style={{ borderColor: 'var(--border)' }}>
                  <input
                    type="checkbox"
                    checked={judgmentDocs.includes(id)}
                    onChange={(event) =>
                      setJudgmentDocs((current) =>
                        event.target.checked ? [...current, id] : current.filter((item) => item !== id),
                      )
                    }
                  />
                  <span className="mono">{id}</span>
                </label>
              ))}
            </div>
          ) : (
            <p className="text-xs muted mb-3">This interaction has no stored document identifiers.</p>
          )}
          <button className="btn btn-primary !py-2 text-xs" onClick={submitJudgment} disabled={savingJudgment}>
            {savingJudgment ? <Loader2 size={12} className="animate-spin" /> : <CheckCircle2 size={12} />} Save judgment
          </button>
        </div>
      )}

      <section className="card p-5">
        <div className="flex items-start gap-2.5">
          <BarChart3 size={15} style={{ color: 'var(--teal)' }} className="mt-0.5" />
          <p className="text-xs leading-relaxed muted">
            <span className="font-semibold" style={{ color: 'var(--text)' }}>Methodology. </span>
            {data?.methodology_note ??
              'Operational metrics are measured directly. Retrieval metrics require human judgments. Clinical accuracy is not claimed.'}
          </p>
        </div>
      </section>
    </div>
  )
}
