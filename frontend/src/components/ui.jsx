import { motion } from 'framer-motion'
import { AlertTriangle, Inbox, Loader2 } from 'lucide-react'
import { Link } from 'react-router-dom'

export function Badge({ children, color = 'var(--muted)', bg, className = '' }) {
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-[0.7rem] font-semibold ${className}`}
      style={{ color, background: bg || 'color-mix(in srgb, currentColor 12%, transparent)' }}
    >
      {children}
    </span>
  )
}

export function Dot({ color }) {
  return (
    <span
      className="h-1.5 w-1.5 rounded-full"
      style={{ background: color, boxShadow: `0 0 8px ${color}` }}
    />
  )
}

export function StatCard({ label, value, hint, icon: Icon, accent = 'var(--teal)' }) {
  return (
    <div className="card p-4 flex flex-col gap-2">
      <div className="flex items-center justify-between">
        <span className="text-[0.74rem] uppercase tracking-[0.12em] text-[color:var(--muted)]">{label}</span>
        {Icon && <Icon size={16} style={{ color: accent }} />}
      </div>
      <div className="text-2xl font-semibold tracking-tight" style={{ color: 'var(--text)' }}>
        {value}
      </div>
      {hint && <p className="text-xs text-[color:var(--muted)] leading-relaxed">{hint}</p>}
    </div>
  )
}

export function SectionTitle({ eyebrow, title, subtitle, action }) {
  return (
    <div className="flex flex-wrap items-end justify-between gap-4 mb-5">
      <div>
        {eyebrow && <p className="eyebrow mb-1.5">{eyebrow}</p>}
        <h2 className="text-xl font-semibold tracking-tight">{title}</h2>
        {subtitle && <p className="muted text-sm mt-1 max-w-2xl">{subtitle}</p>}
      </div>
      {action}
    </div>
  )
}

export function EmptyState({ title, body, action, icon: Icon = Inbox }) {
  return (
    <div className="card-flat p-8 text-center border-dashed">
      <div
        className="mx-auto mb-3 h-11 w-11 rounded-xl grid place-items-center"
        style={{ background: 'var(--accent-soft)', color: 'var(--teal)' }}
      >
        <Icon size={20} />
      </div>
      <h3 className="font-medium mb-1">{title}</h3>
      <p className="text-sm muted max-w-md mx-auto leading-relaxed">{body}</p>
      {action && <div className="mt-4 flex justify-center">{action}</div>}
    </div>
  )
}

export function ErrorState({ message, onRetry }) {
  return (
    <div
      className="rounded-2xl border p-4 flex items-start gap-3"
      style={{ borderColor: 'rgba(239,68,68,0.35)', background: 'rgba(239,68,68,0.07)' }}
    >
      <AlertTriangle size={18} style={{ color: 'var(--danger)' }} className="mt-0.5 shrink-0" />
      <div className="text-sm">
        <p className="font-medium mb-1" style={{ color: 'var(--danger)' }}>
          Request failed
        </p>
        <p className="muted leading-relaxed">{message}</p>
        {onRetry && (
          <button className="btn btn-ghost mt-3 !py-1.5 !px-3 text-xs" onClick={onRetry}>
            Try again
          </button>
        )}
      </div>
    </div>
  )
}

export function Spinner({ label, size = 16 }) {
  return (
    <span className="inline-flex items-center gap-2 text-xs muted">
      <Loader2 size={size} className="animate-spin" />
      {label}
    </span>
  )
}

export function Skeleton({ className = '', height = 16 }) {
  return <div className={`skeleton ${className}`} style={{ height }} />
}

export function MetricRow({ label, value, mono = false }) {
  return (
    <div className="flex items-center justify-between gap-3 py-1.5 text-sm">
      <span className="muted">{label}</span>
      <span className={mono ? 'mono' : 'font-medium'}>{value}</span>
    </div>
  )
}

export function FadeIn({ children, delay = 0, y = 12, className = '' }) {
  return (
    <motion.div
      initial={{ opacity: 0, y }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.45, delay, ease: [0.22, 0.61, 0.36, 1] }}
      className={className}
    >
      {children}
    </motion.div>
  )
}

export function SafetyNotice({ compact = false }) {
  return (
    <div
      className={`flex items-start gap-3 rounded-xl border ${compact ? 'p-3' : 'p-4'}`}
      style={{ borderColor: 'rgba(245,158,11,0.28)', background: 'rgba(245,158,11,0.06)' }}
    >
      <AlertTriangle size={16} className="mt-0.5 shrink-0" style={{ color: 'var(--warn)' }} />
      <p className={`${compact ? 'text-[0.68rem]' : 'text-xs'} leading-relaxed text-[color:var(--muted)]`}>
        <span className="font-semibold" style={{ color: 'var(--warn)' }}>Research prototype. </span>
        MunGPT is an academic research prototype for healthcare information and preliminary symptom
        guidance. It is not a substitute for professional medical assessment, diagnosis, or
        treatment. In an emergency, contact emergency services.
      </p>
    </div>
  )
}

export function CTA({ to, children, variant = 'primary', className = '' }) {
  return (
    <Link to={to} className={`btn btn-${variant} ${className}`}>
      {children}
    </Link>
  )
}
