import { BookOpen, Cpu, Database, FlaskConical, GitBranch, ShieldCheck, Sigma, TriangleAlert } from 'lucide-react'
import { SafetyNotice } from '../components/ui.jsx'

const SECTIONS = [
  ['overview', 'Overview'],
  ['architecture', 'Architecture'],
  ['algorithms', 'Algorithms'],
  ['safety', 'Safety engine'],
  ['apis', 'API integration'],
  ['evaluation', 'Evaluation'],
  ['limitations', 'Limitations'],
  ['privacy', 'Privacy'],
]

function H2({ id, icon: Icon, children }) {
  return (
    <h2 id={id} className="scroll-mt-24 flex items-center gap-2 text-xl font-semibold tracking-tight mt-10 mb-3">
      <Icon size={17} style={{ color: 'var(--teal)' }} />
      {children}
    </h2>
  )
}

function P({ children }) {
  return <p className="text-[0.86rem] leading-[1.7] text-[color:var(--muted)] mb-3">{children}</p>
}

function Key({ children }) {
  return (
    <code className="mono rounded px-1.5 py-0.5" style={{ background: 'var(--accent-soft)', color: 'var(--text)' }}>
      {children}
    </code>
  )
}

export default function Docs() {
  return (
    <div className="px-4 sm:px-6 py-6 max-w-[1180px] mx-auto grid lg:grid-cols-[210px_1fr] gap-8">
      <aside className="hidden lg:block">
        <div className="sticky top-24">
          <p className="text-[0.66rem] uppercase tracking-[0.14em] muted mb-3">Contents</p>
          <nav className="space-y-1">
            {SECTIONS.map(([id, label]) => (
              <a key={id} href={`#${id}`} className="block text-[0.8rem] py-1 muted hover:text-[color:var(--text)] transition-colors">
                {label}
              </a>
            ))}
          </nav>
          <div className="mt-5 rounded-xl border p-3" style={{ borderColor: 'var(--border)' }}>
            <p className="text-[0.68rem] muted leading-relaxed">
              The repository also ships <span className="mono">docs/architecture.md</span>,{' '}
              <span className="mono">algorithms.md</span>, <span className="mono">methodology.md</span> and{' '}
              <span className="mono">limitations.md</span>.
            </p>
          </div>
        </div>
      </aside>

      <article className="min-w-0 max-w-[820px]">
        <div className="flex items-center gap-2 mb-2">
          <BookOpen size={14} style={{ color: 'var(--teal)' }} />
          <span className="eyebrow">Documentation</span>
        </div>
        <h1 className="display text-[2rem] sm:text-[2.3rem]">How MunGPT works</h1>
        <P>
          MunGPT is a research platform, not a product. This page documents what is implemented, how the
          three algorithms differ, and which claims the project deliberately does not make.
        </P>

        <H2 id="overview" icon={GitBranch}>Overview</H2>
        <P>
          Every request follows the same pipeline: shared safety assessment, shared retrieval from live
          medical APIs, then one of three independent algorithms. The algorithms never share
          implementation code beyond the retrieval layer and response schema.
        </P>
        <div className="grid sm:grid-cols-3 gap-3 my-4">
          {[
            ['Rule-Based', 'Deterministic symptom concepts + decision tree. Fails closed and explains every fired rule.'],
            ['NLP', 'TF-IDF over the retrieved corpus, ranked by cosine similarity. Transparent but vocabulary-bound.'],
            ['Semantic', 'MiniLM embeddings + semantic ranking, optional grounded generation with citations.'],
          ].map(([title, body]) => (
            <div key={title} className="rounded-xl border p-3.5" style={{ borderColor: 'var(--border)', background: 'var(--card)' }}>
              <p className="text-sm font-medium mb-1">{title}</p>
              <p className="text-[0.74rem] muted leading-relaxed">{body}</p>
            </div>
          ))}
        </div>

        <H2 id="architecture" icon={Cpu}>Architecture</H2>
        <P>
          React 19 + Vite + Tailwind CSS 4 on the frontend; FastAPI + Pydantic + httpx on the backend.
          Evaluation records live in SQLite. Embeddings run locally through ONNX, so no health text is
          sent to a third party unless an LLM is explicitly configured.
        </P>
        <pre className="mono text-[0.72rem] rounded-xl border p-4 overflow-x-auto scroll-thin mb-3" style={{ borderColor: 'var(--border)', background: 'var(--card)' }}>
{`POST /api/chat/{rule_based|nlp|semantic}
  └─ safety/engine.py         red flags, negation, urgency
  └─ services/retrieval.py    MedlinePlus · Clinical Tables · openFDA · PubMed · Connect
  └─ algorithms/<chosen>/     independent implementation
  └─ database/store.py        metrics row (query text optional)`}
        </pre>
        <P>
          Response schema is shared: chatbot id, algorithm name, response text, urgency, safety flags,
          retrieved sources, relevance scores, processing time, API latency, confidence explanation and
          disclaimer. Pydantic validates every field.
        </P>

        <H2 id="algorithms" icon={Sigma}>Algorithms</H2>
        <p className="text-[0.86rem] font-medium mb-1">Rule-Based Expert System</p>
        <P>
          Symptom concepts are extracted from a curated lexicon with an explicit negation window (four
          tokens before a match). Cluster rules require minimum matches before firing; a decision tree
          then combines safety urgency, cluster urgency and information coverage. Output includes a
          full rule trace so the reasoning can be audited line by line.
        </P>
        <p className="text-[0.86rem] font-medium mb-1">TF-IDF + Cosine Similarity</p>
        <P>
          The query and every retrieved document are normalised, stop-worded and stemmed, then
          vectorised with <Key>ngram_range=(1, 2)</Key>, <Key>sublinear_tf=True</Key> and a 4,000 feature
          cap. Cosine similarity ranks documents. Out-of-vocabulary query terms are reported explicitly,
          because they contribute nothing — a documented limitation of bag-of-words retrieval.
        </P>
        <p className="text-[0.86rem] font-medium mb-1">Sentence Embeddings + RAG</p>
        <P>
          Query and documents are embedded with <Key>all-MiniLM-L6-v2</Key> (384 dimensions, ONNX). The
          top-k documents above a configurable threshold become the context. If an OpenAI-compatible LLM
          key is configured, the model answers strictly from that context with <Key>[n]</Key> citations;
          otherwise the platform returns labelled extractive summaries and states that generation is
          unavailable.
        </P>

        <H2 id="safety" icon={ShieldCheck}>Safety engine</H2>
        <P>
          The safety engine runs before any algorithm and its urgency cannot be lowered downstream.
          Rules cover published emergency warning signs — cardiac chest pain with associated features,
          stroke signs, severe breathlessness, anaphylaxis, uncontrolled bleeding, loss of consciousness,
          seizure, self-harm risk, obstetric bleeding — plus urgent contexts such as rigid abdominal pain,
          inability to keep fluids down, blood in urine and one-sided leg swelling.
        </P>
        <P>
          Negated findings are ignored (<Key>no chest pain</Key> does not escalate). Combination rules
          require two independently present findings. Numeric clinical thresholds are not invented.
        </P>

        <H2 id="apis" icon={Database}>API integration</H2>
        <div className="overflow-x-auto scroll-thin rounded-xl border mb-3" style={{ borderColor: 'var(--border)' }}>
          <table className="w-full text-[0.76rem]">
            <thead style={{ background: 'var(--card-2)' }}>
              <tr className="text-left">
                <th className="p-3 font-medium">Provider</th>
                <th className="p-3 font-medium">Use</th>
                <th className="p-3 font-medium">Failure handling</th>
              </tr>
            </thead>
            <tbody>
              {[
                ['MedlinePlus', 'Health topics, patient education', 'Per-term queries; partial results kept'],
                ['NLM Clinical Tables', 'Condition terminology', 'Single-term lookup, JSON validated'],
                ['openFDA', 'Drug labels, adverse events', '404 treated as "no records", not an outage'],
                ['PubMed / E-utilities', 'Literature metadata', 'AND then OR fallback search'],
                ['MedlinePlus Connect', 'Code → education', 'Requires an explicit code; otherwise skipped'],
              ].map((row) => (
                <tr key={row[0]} className="border-t" style={{ borderColor: 'var(--border)' }}>
                  <td className="p-3 font-medium">{row[0]}</td>
                  <td className="p-3 muted">{row[1]}</td>
                  <td className="p-3 muted">{row[2]}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <P>
          All integrations implement timeouts, retry with exponential backoff, <Key>Retry-After</Key>
          handling, TTL caching, response validation and normalisation into one document schema. Failed
          providers surface as degraded or unavailable — never as invented results.
        </P>

        <H2 id="evaluation" icon={FlaskConical}>Evaluation</H2>
        <P>
          Operational metrics — processing time, API latency, retrieved document counts, safety
          classification — are measured for every request. Retrieval metrics (Precision@K, MRR, nDCG) are
          computed only from human relevance judgments recorded in the console.
        </P>
        <P>
          No accuracy, sensitivity, specificity or F1 score is reported, because this prototype has no
          ground-truth diagnosis labels and retrieval scores are not clinical probabilities.
        </P>

        <H2 id="limitations" icon={TriangleAlert}>Limitations</H2>
        <ul className="space-y-2 text-[0.84rem] muted leading-relaxed mb-3">
          {[
            'The rule base is small and English-only; coverage is deliberately limited and fails closed.',
            'TF-IDF cannot represent synonyms, word order or negation, and scores unseen vocabulary as zero.',
            'All-MiniLM-L6-v2 is a general-purpose embedding model, not medically validated; similarity is not clinical relevance.',
            'An LLM, when configured, can still produce unsupported statements despite grounding instructions.',
            'External APIs change, throttle and occasionally fail; results depend on live provider behaviour.',
            'No clinical validation, no diagnostic labelling, and no patient data were used in this prototype.',
          ].map((item) => (
            <li key={item} className="flex gap-2">
              <span className="mt-1.5 h-1 w-1 rounded-full shrink-0" style={{ background: 'var(--warn)' }} />
              {item}
            </li>
          ))}
        </ul>

        <H2 id="privacy" icon={ShieldCheck}>Privacy</H2>
        <P>
          Conversation text is not persisted unless <Key>MUNGPT_PERSIST_CONVERSATIONS=true</Key>. The
          evaluation store keeps a query hash, document identifiers, scores, urgency and timings. Secrets
          are read from the environment and never exposed to the browser; CORS is restricted to configured
          origins and mutation routes are rate limited.
        </P>

        <div className="mt-8">
          <SafetyNotice />
        </div>
      </article>
    </div>
  )
}
