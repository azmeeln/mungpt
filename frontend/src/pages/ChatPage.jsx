import { useEffect, useMemo, useRef, useState } from 'react'
import { useParams } from 'react-router-dom'
import { AnimatePresence, motion } from 'framer-motion'
import {
  AlertOctagon, ArrowUp, BookOpen, Check, ChevronDown, Clipboard, Copy, FileText, GitBranch,
  Info, Layers, RotateCcw, Send, ShieldAlert, Sparkles, TerminalSquare, Trash2, Workflow, Braces,
} from 'lucide-react'
import { api, BOTS, formatMs, formatTime, urgencyMeta } from '../lib/api.js'
import { RichText } from '../components/RichText.jsx'
import { ErrorState, SafetyNotice } from '../components/ui.jsx'

function SourceCard({ doc, index, score }) {
  return (
    <a
      href={doc.url || '#'}
      target={doc.url ? '_blank' : undefined}
      rel="noreferrer"
      className="block rounded-xl border p-3 transition-colors hover:border-[color:var(--teal)]"
      style={{ borderColor: 'var(--border)', background: 'var(--card-2)' }}
    >
      <div className="flex items-start justify-between gap-2">
        <div className="flex items-center gap-1.5 text-[0.64rem] uppercase tracking-[0.1em] text-[color:var(--muted)]">
          <BookOpen size={10} /> {doc.source}
        </div>
        {score !== undefined && <span className="mono text-[0.66rem]" style={{ color: 'var(--teal)' }}>{score.toFixed(3)}</span>}
      </div>
      <p className="text-[0.82rem] font-medium mt-1 leading-snug">[{index}] {doc.title}</p>
      <p className="text-[0.72rem] muted mt-1 leading-relaxed line-clamp-2">{doc.summary}</p>
    </a>
  )
}

function EmbeddingPlot({ projection }) {
  const points = projection?.documents ?? []
  const query = projection?.query
  if (!query || points.length < 2) return null

  const W = 300
  const H = 180
  const PAD = 20
  const px = (value) => ((value + 1) / 2) * (W - PAD * 2) + PAD
  const py = (value) => H - (((value + 1) / 2) * (H - PAD * 2) + PAD)
  const variance = projection.explained_variance ?? [0, 0]

  return (
    <div>
      <p className="text-[0.66rem] uppercase tracking-[0.12em] muted mb-2">Embedding space</p>
      <svg
        viewBox={`0 0 ${W} ${H}`}
        className="w-full rounded-lg"
        style={{ background: 'var(--bg-2)', maxWidth: 440 }}
        role="img"
        aria-label="Two-dimensional projection of the query and its retrieved documents"
      >
        <line x1={PAD} y1={H / 2} x2={W - PAD} y2={H / 2} stroke="var(--border)" strokeDasharray="3 3" />
        <line x1={W / 2} y1={PAD} x2={W / 2} y2={H - PAD} stroke="var(--border)" strokeDasharray="3 3" />
        {points.map((point) => (
          <g key={point.id}>
            <circle
              cx={px(point.x)}
              cy={py(point.y)}
              r={point.rank === 1 ? 5.5 : 3.6}
              fill={point.rank === 1 ? 'var(--accent)' : 'var(--teal)'}
              opacity={point.rank === 1 ? 1 : 0.55 + Math.max(0, 0.4 - point.rank * 0.06)}
            >
              <title>{`#${point.rank} ${point.label} — similarity ${point.score.toFixed(3)}`}</title>
            </circle>
            {point.rank <= 2 && (
              <text x={px(point.x) + 7} y={py(point.y) + 3} fontSize="7.5" fill="var(--muted)">
                #{point.rank}
              </text>
            )}
          </g>
        ))}
        <g>
          <rect
            x={px(query.x) - 5}
            y={py(query.y) - 5}
            width={10}
            height={10}
            fill="var(--ink)"
            transform={`rotate(45 ${px(query.x)} ${py(query.y)})`}
          >
            <title>Your query</title>
          </rect>
          <text x={px(query.x) - 9} y={py(query.y) + 3} fontSize="8" fill="var(--ink)" fontWeight="600" textAnchor="end">
            query
          </text>
        </g>
      </svg>
      <p className="text-[0.62rem] muted mt-1.5 leading-relaxed">
        {projection.method}. Axis 1 explains {(variance[0] * 100).toFixed(0)}%, axis 2{' '}
        {(variance[1] * 100).toFixed(0)}%. Distance is approximate — PCA compresses 384 dimensions into two.
      </p>
    </div>
  )
}

function AnalysisPanel({ botId, data }) {
  const ranked = data?.ranking ?? []
  const rules = (data?.rules ?? []).filter((rule) => rule.fired)
  const preprocessing = data?.preprocessing ?? {}
  const notes = data?.notes ?? []

  return (
    <div className="mt-3 rounded-xl border p-4 space-y-4" style={{ borderColor: 'var(--border)', background: 'color-mix(in srgb, var(--card-2) 65%, transparent)' }}>
      {botId === 'rule-based' && (
        <>
          <div>
            <p className="text-[0.66rem] uppercase tracking-[0.12em] muted mb-2">Decision path</p>
            <div className="flex flex-wrap items-center gap-1.5 text-[0.72rem]">
              {Object.entries(preprocessing.decision_tree ?? {}).map(([step, value], i, arr) => (
                <span key={step} className="inline-flex items-center gap-1.5">
                  <span className="rounded-md px-2 py-1 border mono" style={{ borderColor: 'var(--border)' }}>
                    {step.replace('step_', 'S')}: {Array.isArray(value) ? (value.length ? value.join(', ') : 'none') : String(value)}
                  </span>
                  {i < arr.length - 1 && <span className="muted">→</span>}
                </span>
              ))}
            </div>
          </div>
          <div className="grid sm:grid-cols-2 gap-3 text-[0.76rem]">
            <div>
              <p className="muted mb-1">Symptoms detected</p>
              <div className="flex flex-wrap gap-1">
                {(preprocessing.symptoms_present ?? []).map((key) => (
                  <span key={key} className="pill" style={{ color: 'var(--teal)' }}>{key}</span>
                ))}
                {!(preprocessing.symptoms_present ?? []).length && <span className="muted">none</span>}
              </div>
            </div>
            <div>
              <p className="muted mb-1">Negated / denied</p>
              <div className="flex flex-wrap gap-1">
                {(preprocessing.symptoms_denied ?? []).map((key) => (
                  <span key={key} className="pill">{key}</span>
                ))}
                {!(preprocessing.symptoms_denied ?? []).length && <span className="muted">none</span>}
              </div>
            </div>
          </div>
        </>
      )}

      {botId === 'nlp' && (
        <div className="space-y-3">
          <div>
            <p className="text-[0.66rem] uppercase tracking-[0.12em] muted mb-2">Preprocessed query</p>
            <p className="mono text-[0.74rem] rounded-md p-2" style={{ background: 'var(--bg-2)' }}>
              {preprocessing.processed_query || '—'}
            </p>
            <div className="flex flex-wrap gap-1 mt-2">
              {(preprocessing.query_terms_in_vocabulary ?? []).map((term) => (
                <span key={term} className="pill" style={{ color: 'var(--teal)' }}>{term}</span>
              ))}
              {(preprocessing.out_of_vocabulary_terms ?? []).map((term) => (
                <span key={term} className="pill" style={{ color: 'var(--danger)' }}>OOV: {term}</span>
              ))}
            </div>
          </div>
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-[0.72rem]">
            {[
              ['Corpus', preprocessing.corpus_size ?? 0],
              ['Features', preprocessing.feature_count ?? 0],
              ['N-grams', (preprocessing.vectoriser?.ngram_range ?? [1, 2]).join('–')],
              ['Threshold', preprocessing.relevance_threshold ?? '—'],
            ].map(([label, value]) => (
              <div key={label} className="rounded-lg border p-2" style={{ borderColor: 'var(--border)' }}>
                <p className="muted text-[0.62rem] uppercase tracking-wide">{label}</p>
                <p className="font-medium mt-0.5">{value}</p>
              </div>
            ))}
          </div>
        </div>
      )}

      {botId === 'semantic' && (
        <div className="space-y-3">
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-[0.72rem]">
            {[
              ['Model', (preprocessing.embedding_model ?? '').split('/').pop() || '—'],
              ['Dimensions', preprocessing.embedding_dimensions ?? '—'],
              ['Docs embedded', preprocessing.documents_embedded ?? 0],
              ['Generation', preprocessing.generation_status ?? '—'],
            ].map(([label, value]) => (
              <div key={label} className="rounded-lg border p-2" style={{ borderColor: 'var(--border)' }}>
                <p className="muted text-[0.62rem] uppercase tracking-wide">{label}</p>
                <p className="font-medium mt-0.5 truncate" title={String(value)}>{value}</p>
              </div>
            ))}
          </div>
          {preprocessing.llm_model && (
            <p className="text-[0.72rem] muted">
              LLM: {preprocessing.llm_provider} · {preprocessing.llm_model} · temperature {preprocessing.temperature}
            </p>
          )}
          <EmbeddingPlot projection={preprocessing.projection} />
        </div>
      )}

      {rules.length > 0 && (
        <div>
          <p className="text-[0.66rem] uppercase tracking-[0.12em] muted mb-2">Rules fired ({rules.length})</p>
          <div className="space-y-1.5 max-h-52 overflow-y-auto scroll-thin pr-1">
            {rules.map((rule) => (
              <div key={rule.rule_id} className="rounded-lg border p-2 text-[0.72rem]" style={{ borderColor: 'var(--border)' }}>
                <div className="flex items-center justify-between gap-2">
                  <span className="font-medium">{rule.label}</span>
                  <span className="mono muted">{rule.rule_id}</span>
                </div>
                <p className="muted mt-0.5">{rule.effect}{rule.evidence?.length ? ` · ${rule.evidence.join(', ')}` : ''}</p>
              </div>
            ))}
          </div>
        </div>
      )}

      {ranked.length > 0 && (
        <div>
          <p className="text-[0.66rem] uppercase tracking-[0.12em] muted mb-2">Ranked documents</p>
          <div className="space-y-1">
            {ranked.slice(0, 5).map((item) => (
              <div key={item.document.id} className="flex items-center gap-2 text-[0.72rem]">
                <span className="mono w-5 muted">{item.rank}</span>
                <span className="flex-1 truncate">{item.document.title}</span>
                <span className="mono" style={{ color: 'var(--teal)' }}>{item.score.toFixed(3)}</span>
              </div>
            ))}
          </div>
        </div>
      )}

      {notes.length > 0 && (
        <ul className="space-y-1">
          {notes.map((note) => (
            <li key={note} className="flex gap-2 text-[0.7rem] muted leading-relaxed">
              <Info size={11} className="mt-0.5 shrink-0" /> {note}
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}

function AssistantMessage({ bot, message }) {
  const [openAnalysis, setOpenAnalysis] = useState(false)
  const [copied, setCopied] = useState(false)
  const data = message.data
  const urgency = urgencyMeta(data.urgency_level)
  const emergency = data.urgency_level === 'emergency'

  if (message.error) {
    return (
      <div className="flex gap-3">
        <Avatar bot={bot} />
        <div className="flex-1 max-w-[860px]">
          <ErrorState message={message.content} />
        </div>
      </div>
    )
  }

  return (
    <motion.div
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.3 }}
      className="flex gap-3"
    >
      <Avatar bot={bot} />
      <div className="flex-1 min-w-0 max-w-[880px]">
        <div className="flex items-center gap-2 mb-1.5 flex-wrap">
          <span className="text-[0.76rem] font-medium">{bot.short}</span>
          <span className="text-[0.66rem] mono muted">{formatTime(message.at)}</span>
          <span className="pill !py-0.5" style={{ color: urgency.color, background: urgency.bg }}>{urgency.label}</span>
          <span className="pill !py-0.5">{formatMs(data.processing_time_ms)}</span>
          <span className="pill !py-0.5">{data.retrieved_sources?.length ?? 0} sources</span>
          {data.generated_by_llm && (
            <span className="pill !py-0.5" style={{ color: 'var(--violet)' }}>LLM generated</span>
          )}
        </div>

        {emergency && (
          <div className="rounded-xl border p-3.5 mb-2.5 flex items-start gap-2.5 pulse-danger" style={{ borderColor: 'rgba(239,68,68,.45)', background: 'rgba(239,68,68,.10)' }}>
            <AlertOctagon size={17} className="mt-0.5 shrink-0" style={{ color: 'var(--danger)' }} />
            <div>
              <p className="text-[0.82rem] font-semibold" style={{ color: 'var(--danger)' }}>
                Emergency warning pattern detected
              </p>
              <p className="text-[0.78rem] mt-0.5 leading-relaxed">{data.safety_message}</p>
            </div>
          </div>
        )}

        <div className="bubble-bot p-4">
          <RichText text={data.response_text} />

          {data.retrieved_sources?.length > 0 && (
            <div className="mt-4">
              <p className="text-[0.66rem] uppercase tracking-[0.12em] muted mb-2">Retrieved sources</p>
              <div className="grid sm:grid-cols-2 gap-2">
                {data.retrieved_sources.map((doc, index) => (
                  <SourceCard
                    key={doc.id}
                    doc={doc}
                    index={index + 1}
                    score={data.relevance_scores?.[index]}
                  />
                ))}
              </div>
            </div>
          )}

          {data.source_statuses?.some((status) => status.status !== 'connected') && (
            <div className="mt-3 flex items-start gap-2 text-[0.7rem] muted">
              <ShieldAlert size={11} className="mt-0.5 shrink-0" style={{ color: 'var(--warn)' }} />
              Some providers were degraded or skipped for this request:{' '}
              {data.source_statuses.filter((s) => s.status !== 'connected').map((s) => `${s.key} (${s.status})`).join(', ')}.
            </div>
          )}

          <div className="mt-3.5 pt-3 border-t flex flex-wrap items-center gap-2" style={{ borderColor: 'var(--border)' }}>
            <button className="btn btn-ghost !py-1 !px-2.5 text-[0.72rem]" onClick={() => setOpenAnalysis((value) => !value)}>
              {bot.id === 'rule_based' ? <GitBranch size={12} /> : bot.id === 'nlp' ? <TerminalSquare size={12} /> : <Layers size={12} />}
              {bot.id === 'rule_based' ? 'View decision path' : bot.id === 'nlp' ? 'View NLP analysis' : 'View semantic analysis'}
              <ChevronDown size={12} className={`transition-transform ${openAnalysis ? 'rotate-180' : ''}`} />
            </button>
            <button
              className="btn btn-ghost !py-1 !px-2.5 text-[0.72rem]"
              onClick={async () => {
                try {
                  await navigator.clipboard.writeText(data.response_text)
                  setCopied(true)
                  setTimeout(() => setCopied(false), 1600)
                } catch {
                  setCopied(false)
                }
              }}
            >
              {copied ? <Check size={12} style={{ color: 'var(--ok)' }} /> : <Copy size={12} />}
              {copied ? 'Copied' : 'Copy'}
            </button>
            <span className="text-[0.66rem] muted ml-auto mono">API {formatMs(data.api_latency_ms)}</span>
          </div>

          <AnimatePresence initial={false}>
            {openAnalysis && data.detail && (
              <motion.div
                initial={{ height: 0, opacity: 0 }}
                animate={{ height: 'auto', opacity: 1 }}
                exit={{ height: 0, opacity: 0 }}
                transition={{ duration: 0.25, ease: 'easeOut' }}
                className="overflow-hidden"
              >
                <AnalysisPanel botId={bot.id === 'rule_based' ? 'rule-based' : bot.id} data={data.detail} />
              </motion.div>
            )}
          </AnimatePresence>
        </div>

        <p className="text-[0.66rem] muted mt-1.5 leading-relaxed">
          {data.confidence_explanation}
        </p>
      </div>
    </motion.div>
  )
}

function Avatar({ bot }) {
  const Icon = bot.id === 'rule_based' ? Workflow : bot.id === 'nlp' ? Braces : Sparkles
  return (
    <div
      className="h-8 w-8 shrink-0 rounded-lg grid place-items-center mt-0.5"
      style={{ background: `color-mix(in srgb, ${bot.color} 15%, transparent)`, color: bot.color }}
    >
      <Icon size={15} />
    </div>
  )
}

function UserMessage({ text, at }) {
  return (
    <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="flex justify-end">
      <div className="max-w-[78%]">
        <div className="bubble-user px-4 py-2.5 text-[0.88rem] leading-relaxed whitespace-pre-wrap">{text}</div>
        <p className="text-[0.64rem] mono muted text-right mt-1">{formatTime(at)}</p>
      </div>
    </motion.div>
  )
}

export default function ChatPage() {
  const { botId } = useParams()
  const bot = useMemo(() => BOTS[botId] ?? BOTS['rule-based'], [botId])
  const [messages, setMessages] = useState([])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [lastQuery, setLastQuery] = useState('')
  const bottomRef = useRef(null)
  const inputRef = useRef(null)

  useEffect(() => {
    setMessages([])
    setInput('')
    setLoading(false)
  }, [botId])

  useEffect(() => {
    if (messages.length > 0) {
      bottomRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' })
    }
  }, [messages, loading])

  const send = async (rawQuery) => {
    const query = (rawQuery ?? input).trim()
    if (!query || loading) return
    setInput('')
    setLastQuery(query)
    setMessages((current) => [...current, { role: 'user', content: query, at: new Date().toISOString() }])
    setLoading(true)
    try {
      const data = await api.chat(bot.id, query)
      setMessages((current) => [
        ...current,
        { role: 'assistant', data, content: data.response_text, at: data.created_at },
      ])
    } catch (error) {
      setMessages((current) => [
        ...current,
        { role: 'assistant', error: true, content: error.message, at: new Date().toISOString() },
      ])
    } finally {
      setLoading(false)
      setTimeout(() => inputRef.current?.focus(), 50)
    }
  }

  const onKeyDown = (event) => {
    if (event.key === 'Enter' && !event.shiftKey) {
      event.preventDefault()
      send()
    }
  }

  return (
    <div className="flex flex-col h-[calc(100vh-57px)]">
      {/* Bot header */}
      <div className={`px-4 sm:px-6 py-3 border-b items-center gap-3 flex-wrap ${messages.length === 0 ? 'hidden sm:flex' : 'flex'}`} style={{ borderColor: 'var(--border)' }}>
        <div className="h-9 w-9 rounded-lg grid place-items-center" style={{ background: `color-mix(in srgb, ${bot.color} 15%, transparent)`, color: bot.color }}>
          {bot.id === 'rule_based' ? <Workflow size={17} /> : bot.id === 'nlp' ? <Braces size={17} /> : <Sparkles size={17} />}
        </div>
        <div className="min-w-0 hidden sm:block">
          <p className="text-sm font-semibold">{bot.name}</p>
          <p className="text-[0.72rem] muted">{bot.algorithm} · {bot.technique}</p>
        </div>
        <div className="ml-auto flex items-center gap-2">
          {messages.length > 0 && (
            <>
              <button
                className="btn btn-ghost !py-1.5 text-xs"
                onClick={() => send(lastQuery)}
                disabled={loading || !lastQuery}
                title="Retry the last request"
              >
                <RotateCcw size={12} /> Retry
              </button>
              <button className="btn btn-ghost !py-1.5 text-xs" onClick={() => setMessages([])}>
                <Trash2 size={12} /> Clear
              </button>
            </>
          )}
        </div>
      </div>

      {/* Messages */}
      <div className="flex-1 overflow-y-auto scroll-thin px-4 sm:px-6 py-5">
        <div className="max-w-[980px] mx-auto space-y-5">
          {messages.length === 0 && (
            <div className="pt-6">
              <div className="card p-6 max-w-2xl mx-auto text-center">
                <div className="flex justify-center mb-4">
                  <div className="h-12 w-12 rounded-2xl grid place-items-center" style={{ background: `color-mix(in srgb, ${bot.color} 15%, transparent)`, color: bot.color }}>
                    <Layers size={22} />
                  </div>
                </div>
                <h2 className="text-lg font-semibold tracking-tight">{bot.name}</h2>
                <p className="text-sm muted mt-1.5 leading-relaxed max-w-md mx-auto">{bot.description}</p>
                <div className="mt-5 grid gap-2 text-left">
                  {bot.starters.map((starter) => (
                    <button
                      key={starter}
                      onClick={() => send(starter)}
                      className="rounded-xl border px-3.5 py-2.5 text-[0.82rem] text-left transition-colors hover:border-[color:var(--teal)]"
                      style={{ borderColor: 'var(--border)', background: 'var(--card-2)' }}
                    >
                      {starter}
                    </button>
                  ))}
                </div>
              </div>
            </div>
          )}

          {messages.map((message, index) =>
            message.role === 'user' ? (
              <UserMessage key={index} text={message.content} at={message.at} />
            ) : (
              <AssistantMessage key={index} bot={bot} message={message} />
            ),
          )}

          {loading && (
            <div className="flex gap-3">
              <Avatar bot={bot} />
              <div className="bubble-bot px-4 py-3 inline-flex items-center gap-2.5">
                <div className="flex items-center gap-1">
                  <span className="typing-dot" />
                  <span className="typing-dot" />
                  <span className="typing-dot" />
                </div>
                <span className="text-[0.76rem] muted">{bot.loading}</span>
              </div>
            </div>
          )}
          <div ref={bottomRef} />
        </div>
      </div>

      {/* Composer */}
      <div className="border-t px-4 sm:px-6 py-3 backdrop-blur-xl" style={{ borderColor: 'var(--border)', background: 'var(--panel)' }}>
        <div className="max-w-[980px] mx-auto">
          <div className="relative">
            <textarea
              ref={inputRef}
              value={input}
              onChange={(event) => setInput(event.target.value)}
              onKeyDown={onKeyDown}
              rows={1}
              placeholder="Ask a health question…"
              className="input !pr-14 resize-none max-h-40"
              style={{ minHeight: 46 }}
              aria-label="Message MunGPT"
            />
            <button
              onClick={() => send()}
              disabled={!input.trim() || loading}
              className="btn btn-primary !p-2.5 absolute right-1.5 bottom-1.5"
              aria-label="Send message"
            >
              <ArrowUp size={15} />
            </button>
          </div>
          <div className="flex flex-wrap items-center gap-x-3 gap-y-1 mt-2 text-[0.66rem] muted">
            <span><kbd className="mono">Enter</kbd> to send</span>
            <span><kbd className="mono">Shift+Enter</kbd> new line</span>
            <span className="inline-flex items-center gap-1"><FileText size={10} /> Sources are cited, never invented</span>
            <span className="ml-auto inline-flex items-center gap-1"><ShieldAlert size={10} /> Not medical advice</span>
          </div>
        </div>
      </div>
      <div className="px-4 sm:px-6 pb-3 backdrop-blur-xl" style={{ background: 'var(--panel)' }}>
        <div className="max-w-[980px] mx-auto">
          <SafetyNotice compact />
        </div>
      </div>
    </div>
  )
}
