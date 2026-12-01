import { useEffect, useMemo, useState } from 'react'
import { AnimatePresence, motion } from 'framer-motion'
import {
  Activity, BarChart3, BookOpen, Bot, ChevronDown, Command, Database, GitCompareArrows,
  LayoutDashboard, Menu, Search, Settings as SettingsIcon, ShieldCheck, X,
} from 'lucide-react'
import { Link, NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom'
import { LogoLockup } from '../components/Logo.jsx'
import { api } from '../lib/api.js'

const NAV = [
  { to: '/app', label: 'Overview', icon: LayoutDashboard, end: true },
  {
    label: 'Chatbots',
    icon: Bot,
    children: [
      { to: '/app/chat/rule-based', label: 'Rule-Based', dot: 'var(--accent)' },
      { to: '/app/chat/nlp', label: 'NLP', dot: 'var(--teal)' },
      { to: '/app/chat/semantic', label: 'Semantic', dot: 'var(--violet)' },
    ],
  },
  { to: '/app/compare', label: 'Compare AI', icon: GitCompareArrows },
  { to: '/app/analytics', label: 'Research Analytics', icon: BarChart3 },
  { to: '/app/sources', label: 'API Sources', icon: Database },
  { to: '/app/docs', label: 'Documentation', icon: BookOpen },
  { to: '/app/settings', label: 'Settings', icon: SettingsIcon },
]

const TITLES = {
  '/app': { title: 'Overview', sub: 'Platform status, chatbot entry points and live research signals' },
  '/app/compare': { title: 'Compare AI', sub: 'One query, three independent algorithms, measured side by side' },
  '/app/analytics': { title: 'Research Analytics', sub: 'Operational measurements recorded from real executions' },
  '/app/sources': { title: 'API Sources', sub: 'Live health checks of the external medical information providers' },
  '/app/docs': { title: 'Documentation', sub: 'Methodology, algorithms and limitations' },
  '/app/settings': { title: 'Settings', sub: 'Appearance, configuration status and data controls' },
}

function titleFor(pathname) {
  if (TITLES[pathname]) return TITLES[pathname]
  if (pathname.startsWith('/app/chat/rule-based'))
    return { title: 'MunGPT Rule-Based', sub: 'Rule-based expert system · explainable triage' }
  if (pathname.startsWith('/app/chat/nlp'))
    return { title: 'MunGPT NLP', sub: 'TF-IDF retrieval · cosine similarity ranking' }
  if (pathname.startsWith('/app/chat/semantic'))
    return { title: 'MunGPT Semantic', sub: 'Sentence embeddings · retrieval-augmented generation' }
  return { title: 'MunGPT', sub: '' }
}

const COMMANDS = [
  { label: 'Overview', to: '/app', group: 'Workspace' },
  { label: 'Chat · Rule-Based', to: '/app/chat/rule-based', group: 'Chatbots' },
  { label: 'Chat · NLP (TF-IDF)', to: '/app/chat/nlp', group: 'Chatbots' },
  { label: 'Chat · Semantic (RAG)', to: '/app/chat/semantic', group: 'Chatbots' },
  { label: 'Compare AI', to: '/app/compare', group: 'Research' },
  { label: 'Research Analytics', to: '/app/analytics', group: 'Research' },
  { label: 'API Sources', to: '/app/sources', group: 'Research' },
  { label: 'Documentation', to: '/app/docs', group: 'Help' },
  { label: 'Settings', to: '/app/settings', group: 'Help' },
]

function CommandPalette({ open, onClose }) {
  const [query, setQuery] = useState('')
  const navigate = useNavigate()

  useEffect(() => {
    if (!open) setQuery('')
  }, [open])

  if (!open) return null
  const results = COMMANDS.filter((command) =>
    command.label.toLowerCase().includes(query.trim().toLowerCase()),
  )

  const choose = (to) => {
    navigate(to)
    onClose()
  }

  return (
    <div className="fixed inset-0 z-[60] flex items-start justify-center pt-[14vh] px-4" role="dialog" aria-modal="true" aria-label="Command palette">
      <div className="absolute inset-0 bg-black/60 backdrop-blur-sm" onClick={onClose} />
      <motion.div
        initial={{ opacity: 0, y: -10, scale: 0.98 }}
        animate={{ opacity: 1, y: 0, scale: 1 }}
        transition={{ duration: 0.18 }}
        className="relative w-full max-w-lg card overflow-hidden"
      >
        <div className="flex items-center gap-2 px-4 py-3 border-b" style={{ borderColor: 'var(--border)' }}>
          <Search size={15} style={{ color: 'var(--muted)' }} />
          <input
            autoFocus
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === 'Escape') onClose()
              if (event.key === 'Enter' && results[0]) choose(results[0].to)
            }}
            placeholder="Jump to a page…"
            className="w-full bg-transparent outline-none text-sm"
            aria-label="Search pages"
          />
          <kbd className="mono text-[0.66rem] muted">ESC</kbd>
        </div>
        <div className="max-h-72 overflow-y-auto scroll-thin py-1.5">
          {results.length ? (
            results.map((command) => (
              <button
                key={command.to}
                onClick={() => choose(command.to)}
                className="w-full flex items-center gap-2 px-4 py-2 text-left text-sm hover:bg-[color:var(--accent-soft)]"
              >
                <span className="flex-1">{command.label}</span>
                <span className="text-[0.66rem] muted">{command.group}</span>
              </button>
            ))
          ) : (
            <p className="px-4 py-6 text-sm muted text-center">No page matches “{query}”.</p>
          )}
        </div>
      </motion.div>
    </div>
  )
}

function ApiStatus() {
  const [state, setState] = useState({ label: 'Checking', color: 'var(--muted)' })

  useEffect(() => {
    let cancelled = false
    const check = async () => {
      try {
        const health = await api.health()
        if (!cancelled) setState({ label: health.status === 'ok' ? 'API online' : health.status, color: 'var(--ok)' })
      } catch {
        if (!cancelled) setState({ label: 'API offline', color: 'var(--danger)' })
      }
    }
    check()
    const timer = setInterval(check, 30000)
    return () => {
      cancelled = true
      clearInterval(timer)
    }
  }, [])

  return (
    <span className="pill !py-1.5" title="Backend health endpoint">
      <span
        className="h-1.5 w-1.5 rounded-full"
        style={{ background: state.color, boxShadow: `0 0 8px ${state.color}` }}
      />
      <span className="hidden sm:inline">{state.label}</span>
    </span>
  )
}

function NavContent({ onNavigate }) {
  const location = useLocation()
  const [open, setOpen] = useState(true)

  return (
    <nav className="flex flex-col gap-1">
      {NAV.map((item) => {
        if (item.children) {
          const active = item.children.some((child) => location.pathname === child.to)
          return (
            <div key={item.label}>
              <button
                onClick={() => setOpen((value) => !value)}
                className={`sidebar-link w-full ${active ? 'text-[color:var(--text)]' : ''}`}
                aria-expanded={open}
              >
                <item.icon size={16} />
                <span className="flex-1 text-left">{item.label}</span>
                <ChevronDown size={14} className={`transition-transform ${open ? '' : '-rotate-90'}`} />
              </button>
              <AnimatePresence initial={false}>
                {open && (
                  <motion.div
                    initial={{ height: 0, opacity: 0 }}
                    animate={{ height: 'auto', opacity: 1 }}
                    exit={{ height: 0, opacity: 0 }}
                    transition={{ duration: 0.22, ease: 'easeOut' }}
                    className="overflow-hidden pl-4"
                  >
                    {item.children.map((child) => (
                      <NavLink
                        key={child.to}
                        to={child.to}
                        onClick={onNavigate}
                        className={({ isActive }) => `sidebar-link mt-0.5 ${isActive ? 'active' : ''}`}
                      >
                        <span className="h-1.5 w-1.5 rounded-full" style={{ background: child.dot }} />
                        {child.label}
                      </NavLink>
                    ))}
                  </motion.div>
                )}
              </AnimatePresence>
            </div>
          )
        }
        return (
          <NavLink
            key={item.to}
            to={item.to}
            end={item.end}
            onClick={onNavigate}
            className={({ isActive }) => `sidebar-link ${isActive ? 'active' : ''}`}
          >
            <item.icon size={16} />
            {item.label}
          </NavLink>
        )
      })}
    </nav>
  )
}

export default function AppLayout() {
  const location = useLocation()
  const [mobileOpen, setMobileOpen] = useState(false)
  const [paletteOpen, setPaletteOpen] = useState(false)
  const meta = useMemo(() => titleFor(location.pathname), [location.pathname])

  useEffect(() => {
    setMobileOpen(false)
  }, [location.pathname])

  useEffect(() => {
    const onKey = (event) => {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === 'k') {
        event.preventDefault()
        setPaletteOpen((value) => !value)
      }
      if (event.key === 'Escape') setPaletteOpen(false)
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [])

  return (
    <div className="min-h-screen flex">
      {/* Desktop sidebar */}
      <aside
        className="hidden lg:flex w-[248px] shrink-0 flex-col border-r px-4 py-5 sticky top-0 h-screen overflow-y-auto scroll-thin sidebar-surface"
        style={{ borderColor: 'var(--border)' }}
      >
        <Link to="/" className="mb-7 px-1">
          <LogoLockup subtitle="Research Platform" />
        </Link>
        <NavContent />
        <div className="mt-auto pt-5">
          <div className="rounded-xl border p-3" style={{ borderColor: 'var(--border)', background: 'var(--card)' }}>
            <div className="flex items-center gap-2 mb-1.5">
              <ShieldCheck size={14} style={{ color: 'var(--teal)' }} />
              <span className="text-[0.72rem] font-semibold uppercase tracking-wider">Safety engine</span>
            </div>
            <p className="text-[0.7rem] leading-relaxed text-[color:var(--muted)]">
              Red-flag screening runs before every algorithm and cannot be overridden.
            </p>
          </div>
        </div>
      </aside>

      {/* Mobile drawer */}
      <AnimatePresence>
        {mobileOpen && (
          <motion.div
            className="fixed inset-0 z-50 lg:hidden"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
          >
            <div className="absolute inset-0 bg-black/55" onClick={() => setMobileOpen(false)} />
            <motion.aside
              initial={{ x: -280 }}
              animate={{ x: 0 }}
              exit={{ x: -280 }}
              transition={{ type: 'spring', stiffness: 320, damping: 32 }}
              className="relative h-full w-[268px] border-r px-4 py-5 flex flex-col"
              style={{ borderColor: 'var(--border)', background: 'var(--bg-2)' }}
            >
              <div className="flex items-center justify-between mb-6">
                <LogoLockup subtitle="Research Platform" />
                <button className="btn btn-ghost !p-2" onClick={() => setMobileOpen(false)} aria-label="Close navigation">
                  <X size={16} />
                </button>
              </div>
              <NavContent onNavigate={() => setMobileOpen(false)} />
            </motion.aside>
          </motion.div>
        )}
      </AnimatePresence>

      <div className="flex-1 min-w-0 flex flex-col">
        <header
          className="sticky top-0 z-30 flex items-center gap-3 px-4 sm:px-6 py-3 border-b glass"
          style={{ borderColor: 'var(--border)' }}
        >
          <button
            className="lg:hidden btn btn-ghost !p-2"
            onClick={() => setMobileOpen(true)}
            aria-label="Open navigation"
          >
            <Menu size={16} />
          </button>
          <div className="min-w-0">
            <h1 className="text-[0.98rem] font-semibold tracking-tight truncate">{meta.title}</h1>
            <p className="text-[0.72rem] text-[color:var(--muted)] truncate">{meta.sub}</p>
          </div>
          <div className="ml-auto flex items-center gap-2">
            <button
              onClick={() => setPaletteOpen(true)}
              className="hidden md:flex items-center gap-2 rounded-xl border px-2.5 py-1.5 text-[0.72rem] text-[color:var(--muted)] hover:text-[color:var(--text)]"
              style={{ borderColor: 'var(--border)', background: 'var(--card)' }}
              aria-label="Open command palette"
            >
              <Command size={12} />
              <span>Ask MunGPT</span>
              <kbd className="mono rounded px-1.5 py-0.5" style={{ background: 'var(--bg-2)' }}>⌘K</kbd>
            </button>
            <ApiStatus />
            <div
              className="h-8 w-8 rounded-full grid place-items-center text-[0.7rem] font-semibold border"
              style={{ borderColor: 'var(--border)', background: 'var(--card)', color: 'var(--teal)' }}
              title="Guest research session"
            >
              G
            </div>
          </div>
        </header>

        <main className="flex-1 min-w-0">
          <Outlet />
        </main>
        <footer className="px-6 py-4 border-t text-[0.7rem] text-[color:var(--muted)] flex flex-wrap gap-x-4 gap-y-1 justify-between" style={{ borderColor: 'var(--border)' }}>
          <span>MunGPT · academic research prototype · not for clinical use</span>
          <span className="inline-flex items-center gap-1.5">
            <Activity size={11} /> All metrics on this platform come from real executions
          </span>
        </footer>
      </div>
      <CommandPalette open={paletteOpen} onClose={() => setPaletteOpen(false)} />
    </div>
  )
}
