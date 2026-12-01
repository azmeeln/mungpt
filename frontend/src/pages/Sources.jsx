import { useEffect, useState } from 'react'
import {
  ArrowUpRight, CheckCircle2, Clock, Database, ExternalLink, Loader2, RefreshCw,
  ServerCrash, ShieldAlert, Timer, WifiOff,
} from 'lucide-react'
import { api, formatMs, statusMeta } from '../lib/api.js'
import { EmptyState, ErrorState, Skeleton } from '../components/ui.jsx'

const STATUS_ICON = {
  connected: CheckCircle2,
  degraded: ShieldAlert,
  unavailable: ServerCrash,
  not_configured: WifiOff,
}

// Provider accent keeps the page colourful while status colour stays semantic.
const PROVIDER_ACCENT = {
  medlineplus: 'var(--accent)',
  clinical_tables: 'var(--teal)',
  openfda: 'var(--violet)',
  ncbi: 'var(--rose)',
  medlineplus_connect: 'var(--amber)',
}

export default function Sources() {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  const load = async () => {
    setLoading(true)
    setError(null)
    try {
      setData(await api.sources())
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load()
  }, [])

  return (
    <div className="px-4 sm:px-6 py-6 max-w-[1180px] mx-auto space-y-6">
      <div className="flex flex-wrap items-end gap-3">
        <div className="mr-auto">
          <h2 className="text-lg font-semibold tracking-tight">External medical information providers</h2>
          <p className="text-sm muted mt-0.5 max-w-2xl">
            Status comes from a live probe of each provider’s real endpoint. A provider is only marked
            connected after a successful request — never inferred.
          </p>
        </div>
        <button className="btn btn-ghost !py-2 text-xs" onClick={load} disabled={loading}>
          <RefreshCw size={13} className={loading ? 'animate-spin' : ''} /> Re-check all
        </button>
      </div>

      {error && <ErrorState message={error} onRetry={load} />}

      {loading && !data ? (
        <div className="grid sm:grid-cols-2 gap-4">
          {[0, 1, 2, 3, 4].map((row) => <Skeleton key={row} height={172} className="rounded-2xl" />)}
        </div>
      ) : data ? (
        <>
          <div
            className="rounded-xl border p-4 flex flex-wrap items-center gap-3"
            style={{
              borderColor: data.overall === 'operational' ? 'rgba(34,197,94,.3)' : 'rgba(245,158,11,.35)',
              background: data.overall === 'operational' ? 'rgba(34,197,94,.06)' : 'rgba(245,158,11,.06)',
            }}
          >
            <span className="text-sm font-medium">
              Overall: {data.overall === 'operational' ? 'All providers responding' : 'Some providers degraded'}
            </span>
            <span className="text-xs muted ml-auto inline-flex items-center gap-1.5">
              <Clock size={12} /> checked {new Date(data.checked_at).toLocaleTimeString()}
            </span>
            <span className="text-xs muted inline-flex items-center gap-1.5">
              <Timer size={12} /> cache {data.cache?.entries ?? 0} entries · ttl {data.cache?.ttl_seconds ?? 0}s
            </span>
          </div>

          <div className="grid sm:grid-cols-2 gap-4">
            {data.sources.map((source) => {
              const meta = statusMeta(source.status)
              const Icon = STATUS_ICON[source.status] ?? Database
              const accent = PROVIDER_ACCENT[source.key] ?? 'var(--teal)'
              return (
                <div key={source.key} className="card p-5 flex flex-col">
                  <div className="flex items-start gap-3">
                    <div className="h-9 w-9 rounded-lg grid place-items-center shrink-0" style={{ background: `color-mix(in srgb, ${accent} 14%, transparent)`, color: accent }}>
                      <Icon size={16} />
                    </div>
                    <div className="min-w-0 flex-1">
                      <div className="flex items-center gap-2 flex-wrap">
                        <h3 className="text-sm font-semibold">{source.name}</h3>
                        <span className="pill !py-0.5" style={{ color: meta.color }}>{meta.label}</span>
                      </div>
                      <p className="text-[0.72rem] muted mt-0.5">{source.provider}</p>
                    </div>
                  </div>

                  <p className="text-[0.78rem] muted leading-relaxed mt-3">{source.purpose}</p>

                  {source.endpoint && (
                    <p className="mono text-[0.66rem] mt-2 break-all" style={{ color: 'var(--teal)' }}>
                      {source.endpoint}
                    </p>
                  )}

                  <div className="mt-3 rounded-lg border p-2.5 text-[0.72rem]" style={{ borderColor: 'var(--border)', background: 'var(--card-2)' }}>
                    <p className="mono break-words">{source.detail || 'No detail reported'}</p>
                  </div>

                  <div className="mt-3 flex items-center gap-3 text-[0.7rem] muted flex-wrap">
                    <span className="inline-flex items-center gap-1"><Database size={11} /> {source.documents ?? 0} docs</span>
                    {source.latency_ms !== null && source.latency_ms !== undefined && (
                      <span className="inline-flex items-center gap-1"><Timer size={11} /> {formatMs(source.latency_ms)}</span>
                    )}
                    {source.last_success && <span className="inline-flex items-center gap-1"><Clock size={11} /> {new Date(source.last_success).toLocaleTimeString()}</span>}
                  </div>

                  <a
                    href={source.documentation}
                    target="_blank"
                    rel="noreferrer"
                    className="mt-4 inline-flex items-center gap-1.5 text-[0.74rem] font-medium"
                    style={{ color: 'var(--teal)' }}
                  >
                    API documentation <ArrowUpRight size={12} />
                  </a>
                </div>
              )
            })}
          </div>

          <div className="card p-5">
            <h3 className="text-sm font-semibold mb-2 flex items-center gap-2">
              <ShieldAlert size={14} style={{ color: 'var(--warn)' }} /> What a status means here
            </h3>
            <ul className="space-y-1.5 text-[0.78rem] muted leading-relaxed">
              <li><strong style={{ color: 'var(--ok)' }}>Connected</strong> — the probe returned parseable records.</li>
              <li><strong style={{ color: 'var(--warn)' }}>Degraded</strong> — the endpoint responded but returned nothing usable for this query.</li>
              <li><strong style={{ color: 'var(--danger)' }}>Unavailable</strong> — timeout, transport error or provider error after retries.</li>
              <li><strong style={{ color: 'var(--muted)' }}>Not configured</strong> — intentionally skipped (MedlinePlus Connect needs a real clinical code; no mapping is guessed).</li>
            </ul>
            <p className="text-[0.7rem] muted mt-3 leading-relaxed">
              When a provider fails, MunGPT reports the failure and continues with the sources that are
              available. It never fabricates a response on behalf of a failed API.
            </p>
          </div>
        </>
      ) : (
        <EmptyState title="No provider data" body="The backend health endpoint returned no source statuses." />
      )}
    </div>
  )
}
