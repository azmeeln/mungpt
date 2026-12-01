import { useEffect, useState } from 'react'
import { motion, AnimatePresence, useReducedMotion } from 'framer-motion'
import {
  ArrowRight, ArrowUpRight, BookOpen, BrainCircuit, Braces, Check, ChevronRight, Database,
  GitCompareArrows, Layers, Menu, Scale, ShieldAlert, ShieldCheck, Sparkles, Workflow, X,
} from 'lucide-react'
import { Link } from 'react-router-dom'
import { LogoLockup } from '../components/Logo.jsx'
import { NeuralField } from '../components/NeuralField.jsx'
import { SafetyNotice } from '../components/ui.jsx'
import { BOT_LIST } from '../lib/api.js'

const reveal = {
  hidden: { opacity: 0, y: 22 },
  show: (delay = 0) => ({
    opacity: 1,
    y: 0,
    transition: { duration: 0.6, delay, ease: [0.22, 0.61, 0.36, 1] },
  }),
}

function NavBar() {
  const [scrolled, setScrolled] = useState(false)
  const [menuOpen, setMenuOpen] = useState(false)

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 12)
    onScroll()
    window.addEventListener('scroll', onScroll, { passive: true })
    return () => window.removeEventListener('scroll', onScroll)
  }, [])

  const links = [
    ['Home', '/'],
    ['About', '#about'],
    ['AI Chatbots', '#chatbots'],
    ['Research', '#research'],
  ]

  return (
    <header
      className={`fixed top-0 inset-x-0 z-50 transition-all ${scrolled ? 'backdrop-blur-xl border-b' : ''}`}
      style={{
        borderColor: scrolled ? 'var(--border)' : 'transparent',
        background: scrolled ? 'color-mix(in srgb, var(--bg) 82%, transparent)' : 'transparent',
      }}
    >
      <div className="page-shell flex items-center gap-4 h-16">
        <Link to="/" aria-label="MunGPT home" className="shrink-0">
          <LogoLockup subtitle="Healthcare AI research" />
        </Link>
        <nav className="hidden md:flex items-center gap-1 ml-2">
          {links.map(([label, href]) => (
            <a
              key={label}
              href={href}
              className="px-3 py-2 text-[0.82rem] rounded-lg text-[color:var(--muted)] hover:text-[color:var(--text)] transition-colors"
            >
              {label}
            </a>
          ))}
        </nav>
        <div className="ml-auto flex items-center gap-2">
          <button
            onClick={() => setMenuOpen((value) => !value)}
            className="btn btn-ghost !p-2 md:hidden"
            aria-label="Toggle navigation menu"
            aria-expanded={menuOpen}
          >
            {menuOpen ? <X size={15} /> : <Menu size={15} />}
          </button>
          <Link to="/app" className="btn btn-primary !py-2 whitespace-nowrap">
            <span className="hidden sm:inline">Open Dashboard</span>
            <span className="sm:hidden">Open</span> <ArrowRight size={14} />
          </Link>
        </div>
      </div>
      <AnimatePresence>
        {menuOpen && (
          <motion.nav
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: 'auto', opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            className="md:hidden overflow-hidden border-t"
            style={{ borderColor: 'var(--border)', background: 'var(--bg-2)' }}
          >
            <div className="page-shell py-3 flex flex-col">
              {links.map(([label, href]) => (
                <a
                  key={label}
                  href={href}
                  onClick={() => setMenuOpen(false)}
                  className="py-2 text-sm text-[color:var(--muted)]"
                >
                  {label}
                </a>
              ))}
            </div>
          </motion.nav>
        )}
      </AnimatePresence>
    </header>
  )
}

function HeroVisual() {
  const reduce = useReducedMotion()
  const chips = [
    { label: 'Safety engine', value: 'runs first', color: 'var(--danger)', top: '4%', left: '0%' },
    { label: 'Algorithms', value: '3 independent', color: 'var(--accent)', top: '38%', left: '8%' },
    { label: 'Medical APIs', value: '5 live sources', color: 'var(--teal)', top: '64%', left: '0%' },
    { label: 'Metrics', value: 'measured', color: 'var(--violet)', bottom: '2%', left: '16%' },
  ]

  return (
    <div className="relative aspect-[6/5] w-full">
      <motion.div
        className="absolute inset-8 hero-halo rounded-full"
        animate={reduce ? {} : { opacity: [0.7, 1, 0.7], scale: [1, 1.03, 1] }}
        transition={{ duration: 7, repeat: Infinity, ease: 'easeInOut' }}
      />
      <div className="absolute inset-0 hero-figure" />
      <NeuralField className="absolute inset-0 h-full w-full" opacity={0.45} density={30} />

      {chips.map((chip, index) => (
        <motion.div
          key={chip.label}
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.5 + index * 0.12, duration: 0.6 }}
          className="absolute rounded-xl border px-3 py-2 backdrop-blur-md"
          style={{
            top: chip.top,
            left: chip.left,
            right: chip.right,
            bottom: chip.bottom,
            borderColor: 'rgba(255,255,255,0.7)',
            background: 'color-mix(in srgb, var(--card) 86%, transparent)',
            boxShadow: '0 18px 36px -26px rgba(21,55,110,0.55)',
          }}
        >
          <div className="flex items-center gap-1.5">
            <span className="h-1.5 w-1.5 rounded-full" style={{ background: chip.color, boxShadow: `0 0 8px ${chip.color}` }} />
            <span className="text-[0.64rem] uppercase tracking-[0.12em] text-[color:var(--muted)]">{chip.label}</span>
          </div>
          <div className="text-[0.78rem] font-medium mt-0.5">{chip.value}</div>
        </motion.div>
      ))}
    </div>
  )
}

const STEPS = [
  { icon: Sparkles, title: 'User query', body: 'Natural-language symptom or condition question.' },
  { icon: ShieldAlert, title: 'Safety assessment', body: 'Shared red-flag screening and urgency classification.' },
  { icon: Database, title: 'Medical API retrieval', body: 'MedlinePlus, Clinical Tables, openFDA, PubMed and Connect.' },
  { icon: BrainCircuit, title: 'AI processing', body: 'Rules, TF-IDF or embeddings — three independent paths.' },
  { icon: BookOpen, title: 'Grounded response', body: 'Answer with citations, metrics and stated limitations.' },
]

const SOURCES = [
  { name: 'MedlinePlus', provider: 'U.S. National Library of Medicine', what: 'Health topics and patient education', marks: 'XML web service' },
  { name: 'Clinical Tables', provider: 'NLM', what: 'Condition terminology and synonyms', marks: 'JSON API' },
  { name: 'openFDA', provider: 'U.S. FDA', what: 'Drug labels and reported adverse events', marks: 'JSON API' },
  { name: 'PubMed', provider: 'NCBI / NIH', what: 'Biomedical literature metadata', marks: 'E-utilities' },
  { name: 'MedlinePlus Connect', provider: 'NLM', what: 'Clinical code → patient education', marks: 'FHIR-adjacent API' },
]

export default function Landing() {
  return (
    <div className="min-h-screen">
      <NavBar />

      {/* Hero */}
      <section className="relative overflow-hidden pt-28 pb-20 md:pt-36 md:pb-24">
        <div
          className="absolute inset-0 -z-10 mesh-hero opacity-45"
          style={{
            WebkitMaskImage: 'linear-gradient(to bottom, #000 0%, #000 52%, transparent 100%)',
            maskImage: 'linear-gradient(to bottom, #000 0%, #000 52%, transparent 100%)',
          }}
        />
        <div className="absolute inset-0 -z-10 hero-veil" />
        <div
          className="absolute -z-10 left-1/2 top-10 h-[460px] w-[900px] -translate-x-1/2 rounded-full blur-3xl opacity-50"
          style={{ background: 'radial-gradient(circle, rgba(120,170,255,0.32), transparent 65%)' }}
        />
        <div className="page-shell grid lg:grid-cols-[1.08fr_.92fr] gap-14 items-center">
          <div>
            <motion.div variants={reveal} initial="hidden" animate="show" custom={0}>
              <span className="pill !py-1.5" style={{ borderColor: 'rgba(20,184,166,.35)', color: 'var(--teal)' }}>
                <Sparkles size={12} /> AI-powered healthcare chatbot research platform
              </span>
            </motion.div>
            <motion.h1
              variants={reveal}
              initial="hidden"
              animate="show"
              custom={0.08}
              className="display text-[2.6rem] sm:text-[3.3rem] lg:text-[3.6rem] mt-5"
            >
              Smarter healthcare
              <br />
              conversations,{' '}
              <span className="gradient-text">powered by AI.</span>
            </motion.h1>
            <motion.p
              variants={reveal}
              initial="hidden"
              animate="show"
              custom={0.16}
              className="mt-5 text-[1.02rem] leading-relaxed max-w-xl text-[color:var(--muted)]"
            >
              Explore healthcare information through three distinct AI approaches — combining medical
              knowledge retrieval, natural language processing, and intelligent reasoning. Every answer
              is measured, cited, and honest about what it cannot know.
            </motion.p>
            <motion.div variants={reveal} initial="hidden" animate="show" custom={0.24} className="mt-8 flex flex-wrap gap-3">
              <Link to="/app" className="btn btn-primary !px-5 !py-3">
                Explore MunGPT <ArrowRight size={16} />
              </Link>
              <a href="#research" className="btn btn-ghost !px-5 !py-3">
                Explore the research <ArrowUpRight size={15} />
              </a>
            </motion.div>
            <motion.div
              variants={reveal}
              initial="hidden"
              animate="show"
              custom={0.32}
              className="mt-9 stat-strip grid grid-cols-2 sm:grid-cols-4 max-w-xl overflow-hidden"
            >
              {[
                ['3', 'independent algorithms', 'var(--accent)'],
                ['5', 'live medical APIs', 'var(--teal)'],
                ['1', 'shared safety engine', 'var(--violet)'],
                ['0', 'CSV datasets', 'var(--rose)'],
              ].map(([value, label, color], index) => (
                <div
                  key={label}
                  className={[
                    'p-3.5',
                    index === 1 || index === 3 ? 'border-l' : '',
                    index >= 2 ? 'border-t sm:border-t-0' : '',
                    index === 2 ? 'sm:border-l' : '',
                  ].join(' ')}
                  style={{ borderColor: 'color-mix(in srgb, var(--border) 70%, transparent)' }}
                >
                  <div className="text-xl font-semibold tracking-tight" style={{ color }}>
                    {value}
                  </div>
                  <div className="text-[0.66rem] leading-snug text-[color:var(--muted)]">{label}</div>
                </div>
              ))}
            </motion.div>
          </div>
          <motion.div variants={reveal} initial="hidden" animate="show" custom={0.2}>
            <HeroVisual />
          </motion.div>
        </div>
      </section>

      {/* Chatbots */}
      <section id="chatbots" className="py-20">
        <div className="page-shell">
          <motion.div
            initial={{ opacity: 0, y: 18 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true, margin: '-80px' }}
            transition={{ duration: 0.5 }}
            className="max-w-2xl mb-10"
          >
            <p className="eyebrow mb-2">Three approaches</p>
            <h2 className="display text-[2rem] sm:text-[2.35rem]">One question. Three ways to reason.</h2>
            <p className="muted mt-3 leading-relaxed">
              Each chatbot is a genuinely separate implementation — different data structures, different
              failure modes, different things worth measuring.
            </p>
          </motion.div>

          <div className="grid md:grid-cols-3 gap-5">
            {BOT_LIST.map((bot, index) => (
              <motion.div
                key={bot.id}
                initial={{ opacity: 0, y: 26 }}
                whileInView={{ opacity: 1, y: 0 }}
                viewport={{ once: true, margin: '-60px' }}
                transition={{ duration: 0.55, delay: index * 0.09 }}
                className="card bot-card p-6 relative overflow-hidden group"
                style={{
                  ['--bot']: bot.color,
                  backgroundImage: `linear-gradient(180deg, color-mix(in srgb, ${bot.color} 8%, transparent), transparent 58%)`,
                }}
              >
                <div
                  className="absolute inset-x-0 top-0 h-px opacity-70"
                  style={{ background: `linear-gradient(90deg, transparent, ${bot.color}, transparent)` }}
                />
                <div
                  className="h-11 w-11 rounded-xl grid place-items-center mb-4"
                  style={{ background: `color-mix(in srgb, ${bot.color} 15%, transparent)`, color: bot.color }}
                >
                  {index === 0 ? <Workflow size={20} /> : index === 1 ? <Braces size={20} /> : <Layers size={20} />}
                </div>
                <h3 className="text-lg font-semibold tracking-tight">{bot.name}</h3>
                <p className="text-[0.7rem] uppercase tracking-[0.12em] mt-1" style={{ color: bot.color }}>
                  {bot.technique}
                </p>
                <p className="text-sm muted leading-relaxed mt-3">{bot.description}</p>
                <ul className="mt-4 space-y-1.5">
                  {['Shared retrieval layer', 'Shared safety engine', 'Full technical trace'].map((item) => (
                    <li key={item} className="flex items-center gap-2 text-[0.78rem] text-[color:var(--muted)]">
                      <Check size={12} style={{ color: bot.color }} /> {item}
                    </li>
                  ))}
                </ul>
                <Link
                  to={`/app/chat/${bot.path}`}
                  className="mt-6 inline-flex items-center gap-1.5 text-sm font-medium transition-transform group-hover:translate-x-0.5"
                  style={{ color: bot.color }}
                >
                  Explore {bot.short} <ChevronRight size={14} />
                </Link>
              </motion.div>
            ))}
          </div>
        </div>
      </section>

      {/* How it works */}
      <section id="about" className="py-20 border-t mesh-band texture-hex" style={{ borderColor: 'var(--border)' }}>
        <div className="page-shell">
          <div className="max-w-2xl mb-10">
            <p className="eyebrow mb-2">How it works</p>
            <h2 className="display text-[2rem] sm:text-[2.3rem]">Safety first, then retrieval, then reasoning.</h2>
            <p className="muted mt-3 leading-relaxed">
              The pipeline is identical for all three chatbots so their differences are algorithmic,
              not architectural.
            </p>
          </div>
          <div className="relative grid lg:grid-cols-5 gap-4">
            <div className="hidden lg:block absolute left-6 right-6 top-[46px] h-px" style={{ background: 'linear-gradient(90deg, var(--accent), var(--teal), var(--violet))', opacity: 0.35 }} />
            {STEPS.map((step, index) => (
              <motion.div
                key={step.title}
                initial={{ opacity: 0, y: 18 }}
                whileInView={{ opacity: 1, y: 0 }}
                viewport={{ once: true }}
                transition={{ duration: 0.45, delay: index * 0.08 }}
                className="relative card-flat p-4 z-10"
              >
                <div className="flex items-center justify-between mb-3">
                  <div className="h-9 w-9 rounded-lg grid place-items-center" style={{ background: 'var(--accent-soft)', color: 'var(--teal)' }}>
                    <step.icon size={16} />
                  </div>
                  <span className="mono text-[0.68rem] text-[color:var(--muted)]">0{index + 1}</span>
                </div>
                <h3 className="text-sm font-semibold">{step.title}</h3>
                <p className="text-[0.76rem] muted leading-relaxed mt-1.5">{step.body}</p>
              </motion.div>
            ))}
          </div>
        </div>
      </section>

      {/* Research comparison */}
      <section id="research" className="py-20 border-t" style={{ borderColor: 'var(--border)' }}>
        <div className="page-shell grid lg:grid-cols-[.9fr_1.1fr] gap-12 items-start">
          <div>
            <p className="eyebrow mb-2">Research</p>
            <h2 className="display text-[2rem] sm:text-[2.3rem]">Why three algorithms?</h2>
            <p className="muted mt-4 leading-relaxed">
              Deterministic rules are auditable but brittle. TF-IDF is transparent but blind to meaning.
              Embeddings understand paraphrase but cost compute and invite hallucination. MunGPT holds
              query, sources and safety constant so those trade-offs can be observed rather than asserted.
            </p>
            <div className="mt-6 space-y-3">
              {[
                ['Same inputs', 'Every chatbot receives the identical query and document pool.'],
                ['Measured outputs', 'Latency, retrieval counts and safety classification are recorded per request.'],
                ['No synthetic results', 'Statistics appear only after real executions; no ground-truth diagnosis is invented.'],
              ].map(([title, body]) => (
                <div key={title} className="flex gap-3">
                  <div className="mt-1 h-5 w-5 shrink-0 rounded-md grid place-items-center" style={{ background: 'rgba(34,197,94,.14)', color: 'var(--ok)' }}>
                    <Check size={12} />
                  </div>
                  <div>
                    <p className="text-sm font-medium">{title}</p>
                    <p className="text-[0.8rem] muted leading-relaxed">{body}</p>
                  </div>
                </div>
              ))}
            </div>
            <Link to="/app/compare" className="btn btn-primary mt-7">
              <GitCompareArrows size={15} /> Run a live comparison
            </Link>
          </div>

          <div className="card overflow-hidden">
            <div className="px-5 py-4 border-b flex items-center justify-between" style={{ borderColor: 'var(--border)' }}>
              <span className="text-sm font-medium">Processing differences</span>
              <span className="pill"><Scale size={11} /> Held constant</span>
            </div>
            <div className="overflow-x-auto scroll-thin">
              <table className="w-full text-[0.78rem]">
                <thead>
                  <tr className="text-left" style={{ color: 'var(--muted)' }}>
                    <th className="px-5 py-3 font-medium">Dimension</th>
                    <th className="px-3 py-3 font-medium">Rule-Based</th>
                    <th className="px-3 py-3 font-medium">NLP</th>
                    <th className="px-5 py-3 font-medium">Semantic</th>
                  </tr>
                </thead>
                <tbody>
                  {[
                    ['Decision basis', 'Curated rules + tree', 'Shared vocabulary', 'Embedding distance'],
                    ['Explainability', 'Rule trace', 'Term weights', 'Similarity + context'],
                    ['Negation handling', 'Explicit', 'None', 'Implicit'],
                    ['Unseen wording', 'Fails closed', 'Scores zero', 'Generalises'],
                    ['Compute', 'Negligible', 'Low', 'Embedding model'],
                  ].map((row, index) => (
                    <tr key={row[0]} className="border-t" style={{ borderColor: 'var(--border)', background: index % 2 ? 'color-mix(in srgb, var(--card-2) 40%, transparent)' : 'transparent' }}>
                      <td className="px-5 py-3 font-medium">{row[0]}</td>
                      <td className="px-3 py-3 text-[color:var(--muted)]">{row[1]}</td>
                      <td className="px-3 py-3 text-[color:var(--muted)]">{row[2]}</td>
                      <td className="px-5 py-3 text-[color:var(--muted)]">{row[3]}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      </section>

      {/* Sources */}
      <section className="py-16 border-t mesh-band texture-hex" style={{ borderColor: 'var(--border)' }}>
        <div className="page-shell">
          <div className="flex flex-wrap items-end justify-between gap-4 mb-8">
            <div>
              <p className="eyebrow mb-2">Medical API sources</p>
              <h2 className="text-2xl font-semibold tracking-tight">Live data, not a bundled dataset.</h2>
            </div>
            <Link to="/app/sources" className="text-sm inline-flex items-center gap-1.5" style={{ color: 'var(--teal)' }}>
              View live status <ArrowUpRight size={14} />
            </Link>
          </div>
          <div className="grid sm:grid-cols-2 lg:grid-cols-5 gap-3">
            {SOURCES.map((source) => (
              <div key={source.name} className="card-flat p-4">
                <div className="flex items-center gap-2 mb-2">
                  <Database size={14} style={{ color: 'var(--teal)' }} />
                  <span className="text-sm font-medium">{source.name}</span>
                </div>
                <p className="text-[0.72rem] muted leading-relaxed">{source.what}</p>
                <p className="text-[0.66rem] mt-2.5 text-[color:var(--muted)] opacity-80">{source.provider}</p>
                <p className="mono text-[0.62rem] mt-1" style={{ color: 'var(--teal)' }}>{source.marks}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Safety */}
      <section className="py-20 border-t" style={{ borderColor: 'var(--border)' }}>
        <div className="page-shell grid lg:grid-cols-[1fr_1fr] gap-10 items-center">
          <div>
            <div className="flex items-center gap-2 mb-3">
              <ShieldCheck size={16} style={{ color: 'var(--teal)' }} />
              <p className="eyebrow !text-[color:var(--teal)]">Safety and limitations</p>
            </div>
            <h2 className="display text-[1.9rem] sm:text-[2.2rem]">A research prototype that knows what it is.</h2>
            <p className="muted mt-4 leading-relaxed">
              MunGPT never claims a diagnosis, never prescribes, and never overrides an emergency
              escalation with reassurance. Retrieval metrics are not clinical accuracy, and the platform
              says so wherever those numbers appear.
            </p>
            <div className="mt-6 flex flex-wrap gap-2">
              {['No diagnosis claim', 'No dosage advice', 'Emergency escalation', 'Cited sources', 'Stated uncertainty'].map((item) => (
                <span key={item} className="pill">{item}</span>
              ))}
            </div>
          </div>
          <div className="space-y-3">
            <SafetyNotice />
            <div className="card-flat p-4 flex gap-3">
              <ShieldAlert size={16} className="mt-0.5 shrink-0" style={{ color: 'var(--danger)' }} />
              <p className="text-xs leading-relaxed text-[color:var(--muted)]">
                Emergency red flags trigger an immediate escalation message with the configured local
                emergency number (default 999, Malaysia) before any algorithm output is shown.
              </p>
            </div>
            <div className="card-flat p-4 flex gap-3">
              <Scale size={16} className="mt-0.5 shrink-0" style={{ color: 'var(--violet)' }} />
              <p className="text-xs leading-relaxed text-[color:var(--muted)]">
                Precision@K, MRR and nDCG appear only after a human records relevance judgments; latency
                and escalation rates are measured directly from each execution.
              </p>
            </div>
          </div>
        </div>
      </section>

      <footer className="border-t py-12" style={{ borderColor: 'var(--border)', background: 'var(--bg-2)' }}>
        <div className="page-shell grid md:grid-cols-4 gap-8">
          <div className="md:col-span-2">
            <LogoLockup subtitle="Research Platform" />
            <p className="text-sm muted mt-4 max-w-sm leading-relaxed">
              An academic Final Year Project investigating rule-based, statistical and semantic
              approaches to healthcare information retrieval.
            </p>
            <p className="text-[0.7rem] mt-4 text-[color:var(--muted)] max-w-md leading-relaxed">
              MunGPT is not a medical device. It does not provide diagnosis, treatment or prescriptions.
              In an emergency, contact your local emergency number.
            </p>
          </div>
          <div>
            <p className="text-[0.72rem] uppercase tracking-[0.14em] mb-3 text-[color:var(--muted)]">Platform</p>
            <ul className="space-y-2 text-sm">
              <li><Link to="/app" className="hover:opacity-80">Dashboard</Link></li>
              <li><Link to="/app/compare" className="hover:opacity-80">Compare AI</Link></li>
              <li><Link to="/app/analytics" className="hover:opacity-80">Analytics</Link></li>
              <li><Link to="/app/docs" className="hover:opacity-80">Methodology</Link></li>
            </ul>
          </div>
          <div>
            <p className="text-[0.72rem] uppercase tracking-[0.14em] mb-3 text-[color:var(--muted)]">Stack</p>
            <ul className="space-y-2 text-sm text-[color:var(--muted)]">
              <li>React · Vite · Tailwind</li>
              <li>FastAPI · Pydantic · httpx</li>
              <li>scikit-learn · fastembed</li>
              <li>MedlinePlus · openFDA · NCBI</li>
            </ul>
          </div>
        </div>
        <div className="page-shell mt-10 pt-5 border-t flex flex-wrap gap-3 justify-between text-[0.7rem] text-[color:var(--muted)]" style={{ borderColor: 'var(--border)' }}>
          <span>© {new Date().getFullYear()} MunGPT. Research use only.</span>
          <span>API attribution: U.S. National Library of Medicine, U.S. Food and Drug Administration, NCBI.</span>
        </div>
      </footer>
    </div>
  )
}
