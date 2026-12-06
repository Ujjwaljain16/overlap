import { useEffect, useState, type ReactNode } from 'react'
import { api, type Coverage } from '../api'
import { authEnabled } from '../auth'
import '../landing.css'

// The mockups use invented people and companies so the page never advertises a real person.
const EXAMPLE_PEOPLE = [
  { name: 'Ananya Rao', role: 'Co-founder & CTO at Lumen Labs', tag: 'IIT Madras', fit: 85 },
  { name: 'Kabir Shah', role: 'Co-founder & CEO at Tessera AI', tag: 'Ex-Razorpay', fit: 80 },
  { name: 'Meghna Iyer', role: 'Co-founder at Patchwork', tag: 'Kubernetes', fit: 75 },
  { name: 'Rohan Das', role: 'Co-founder & CTO at Ledgerline', tag: 'Fintech', fit: 70 },
]

const FAQ = [
  {
    q: 'What does Overlap do?',
    a: 'It reads your CV, ranks founders at Indian startups by how well the company fits what you want and by what you genuinely have in common, and drafts a short email from those facts for you to edit.',
  },
  {
    q: 'Who is it for?',
    a: 'Students and early-career engineers looking for SDE, full-stack or applied-AI roles at Indian startups, especially people without a network to lean on.',
  },
  {
    q: 'Will it email founders for me?',
    a: 'No. This build delivers only to your own test inbox. The recipient is fixed on the server, so a founder can never be emailed by mistake. You decide what to send, from your own mail client.',
  },
  {
    q: 'Where does the startup data come from?',
    a: "Each company's own website, careers pages and engineering blog, plus public directories and openly licensed funding data. Every fact links to its source and the date we retrieved it. If we don't know something, it shows as unknown.",
  },
  {
    q: 'How are founders ranked?',
    a: 'Two scores kept apart: career fit (sector, stage, hiring, your skills against their product) and shared background (same college, past employer, interests, city). You choose how much each one counts.',
  },
  {
    q: 'What happens to my CV?',
    a: authEnabled
      ? 'It is stored in your account, and the database only ever shows your rows to you. To read it, the CV text is sent once to the AI model (Groq, gpt-oss-20b); founders never see it. "Reset profile" deletes your CV text, facts, drafts and history, and "Delete account" removes everything, including your sign-in.'
      : 'It stays on your machine, in a local database. One click on "Reset profile" deletes your CV text, facts, drafts and history.',
  },
]

function Window({ children, label }: { children: ReactNode; label: string }) {
  return (
    <div className="lp-window" aria-label={label}>
      <div className="lp-window-bar">
        <span />
        <span />
        <span />
        <em>{label}</em>
      </div>
      <div className="lp-window-body">{children}</div>
    </div>
  )
}

function RankedMock() {
  return (
    <div className="lp-ranked">
      <div className="lp-ranked-head">
        <strong>People</strong>
        <span>ranked for you</span>
      </div>
      {EXAMPLE_PEOPLE.map((p, i) => (
        <div key={p.name} className="lp-person">
          <span className="lp-rank">{i + 1}</span>
          <span className="lp-avatar">{p.name.split(' ').map((x) => x[0]).join('')}</span>
          <span className="lp-person-text">
            <strong>{p.name}</strong>
            <small>{p.role}</small>
          </span>
          <span className="lp-tag">{p.tag}</span>
          <span className="lp-bar">
            <span style={{ width: `${p.fit}%` }} />
          </span>
        </div>
      ))}
    </div>
  )
}

function ReadMock() {
  const rows: [string, string, string][] = [
    ['College', 'IIT Madras', 'B.Tech CSE, 2022 – 2026'],
    ['Internship', 'Razorpay', 'SDE Intern, May – Jul 2025'],
    ['Project', 'PaperPal', 'RAG chatbot over research papers'],
    ['Skills', 'Python, React, FastAPI', 'Skills section'],
    ['Interests', 'Badminton, travel', 'Your answer'],
  ]
  return (
    <div className="lp-read">
      <strong>What Overlap read</strong>
      {rows.map(([k, v, from]) => (
        <div key={k} className="lp-read-row">
          <span>{k}</span>
          <span>
            {v}
            <small>“{from}”</small>
          </span>
          <span className="lp-check">✓</span>
        </div>
      ))}
    </div>
  )
}

function EmailMock() {
  return (
    <div className="lp-email">
      <div className="lp-email-field">
        <span>Subject</span>Fellow IIT Madras: SDE internship at Lumen Labs?
      </div>
      <p>Hi Ananya,</p>
      <p>
        I'm Kavya, a final-year CS student. <mark>Like you, I studied at IIT Madras.</mark>
      </p>
      <p>
        <mark className="them">Lumen Labs is building an open-source observability platform.</mark> Recently I built PaperPal, a RAG
        chatbot over research papers.
      </p>
      <p>Would you be open to a 15-minute call, or could you point me to the right person?</p>
      <div className="lp-facts">
        <span className="you">You · education · IIT Madras</span>
        <span className="them">Them · education · IIT Madras ↗</span>
        <span className="them">Them · product ↗</span>
      </div>
    </div>
  )
}

function FunnelMock() {
  const steps = [
    ['Drafted', 24],
    ['Sent', 18],
    ['Replied', 6],
    ['Call booked', 3],
  ] as const
  return (
    <div className="lp-funnel">
      {steps.map(([label, n]) => (
        <div key={label}>
          <strong>{n}</strong>
          <span>{label}</span>
        </div>
      ))}
    </div>
  )
}

export default function Landing() {
  const [cov, setCov] = useState<Coverage | null>(null)
  useEffect(() => {
    api.coverage().then(setCov).catch(() => setCov(null))
  }, [])

  return (
    <div className="lp">
      <header className="lp-nav">
        <a href="#" className="lp-logo" aria-label="Overlap, back to top">
          <span className="lp-mark">◐</span> overlap
        </a>
        <nav aria-label="Site">
          <a href="#how" onClick={(e) => (e.preventDefault(), document.getElementById('how')?.scrollIntoView({ behavior: 'smooth' }))}>
            How it works
          </a>
          <a href="#data">Data</a>
          <a href="#faq" onClick={(e) => (e.preventDefault(), document.getElementById('faq')?.scrollIntoView({ behavior: 'smooth' }))}>
            FAQ
          </a>
        </nav>
        <a href="#background" className="lp-signin">
          Open app
        </a>
      </header>

      <section className="lp-hero">
        <h1>
          Cold outreach to Indian startup founders, <em>built on what you share</em>
        </h1>
        <p>
          <strong>Overlap</strong> ranks founders worth your time and drafts short, honest emails from the things you genuinely
          have in common.
        </p>
        <a href="#start" className="lp-cta">
          Try it out <span aria-hidden>→</span>
        </a>
        <div className="lp-hero-window">
          <Window label="overlap · discover">
            <RankedMock />
          </Window>
        </div>
      </section>

      <section className="lp-sources" aria-label="Where the data comes from">
        <span>Every fact links back to where it came from</span>
        <div>
          <b>Company websites</b>
          <b>Careers pages</b>
          <b>Engineering blogs</b>
          <b>Accelerator directories</b>
          <b>Open funding data</b>
        </div>
      </section>

      <section id="how" className="lp-steps">
        <div className="lp-step">
          <div className="lp-step-text">
            <span className="lp-num">1</span>
            <h2>Add your background</h2>
            <p>Upload your CV or paste your profile, then answer a few questions. You see each fact we found next to the line it came from, and you keep only the ones that are right.</p>
          </div>
          <Window label="background">
            <ReadMock />
          </Window>
        </div>
        <div className="lp-step reverse">
          <div className="lp-step-text">
            <span className="lp-num">2</span>
            <h2>Find the right founders</h2>
            <p>Founders are ranked on career fit and shared background, kept as two separate scores. Each one comes with its reasons and sources, and anything we don't know is shown as unknown, not as a mismatch.</p>
          </div>
          <Window label="discover">
            <RankedMock />
          </Window>
        </div>
        <div className="lp-step">
          <div className="lp-step-text">
            <span className="lp-num">3</span>
            <h2>Review and send</h2>
            <p>Pick an angle and get a short email where every sentence is tied to a fact you can check. Edit it, then send a test to your own inbox. Nothing ever goes to a founder automatically.</p>
          </div>
          <Window label="messages">
            <EmailMock />
          </Window>
        </div>
        <div className="lp-step reverse">
          <div className="lp-step-text">
            <span className="lp-num">4</span>
            <h2>Track every conversation</h2>
            <p>Move people from drafted to sent, replied and call booked. Add notes and follow-up dates, and see each person's full timeline.</p>
          </div>
          <Window label="outreach · example numbers">
            <FunnelMock />
          </Window>
        </div>
      </section>

      <section className="lp-band">
        <h2>Indian startups in AI, devtools, SaaS and fintech, ranked against your background</h2>
        <div className="lp-band-stats">
          <div>
            <strong>{cov ? cov.companies : '—'}</strong>
            <span>startups, hand-curated</span>
          </div>
          <div>
            <strong>{cov ? cov.founders : '—'}</strong>
            <span>founders</span>
          </div>
          <div>
            <strong>{cov ? cov.facts : '—'}</strong>
            <span>facts, each with a source</span>
          </div>
        </div>
      </section>

      <section className="lp-price">
        <div className="lp-price-card">
          <span className="lp-plan">Open source</span>
          <div className="lp-amount">
            ₹0<small> / forever</small>
          </div>
          <p className="muted">
            {authEnabled
              ? 'Sign in with Google, or try it without an account. No card, no paid services.'
              : 'Runs on your laptop. No accounts, no API keys, no paid services.'}
          </p>
          <ul>
            <li>
              <strong>{authEnabled ? 'AI drafts, every day' : 'Unlimited drafts'}</strong>
              <span>
                {authEnabled
                  ? 'A daily allowance of AI drafts; after that, drafts come from a fact-based template.'
                  : 'Generated locally from facts, with no model bill.'}
              </span>
            </li>
            <li>
              <strong>Every founder, ranked for you</strong>
              <span>Two scores, with reasons and sources for each.</span>
            </li>
            <li>
              <strong>Safe sending</strong>
              <span>Test messages go only to your own inbox.</span>
            </li>
            <li>
              <strong>Pipeline tracking</strong>
              <span>Statuses, notes, follow-ups and a timeline.</span>
            </li>
          </ul>
          <a href="#start" className="lp-cta block">
            Get started
          </a>
        </div>
      </section>

      <section id="faq" className="lp-faq">
        <h2>Questions</h2>
        {FAQ.map((f) => (
          <details key={f.q}>
            <summary>{f.q}</summary>
            <p>{f.a}</p>
          </details>
        ))}
      </section>

      <section className="lp-final">
        <h2>Upload your CV and see who you overlap with.</h2>
        <a href="#start" className="lp-cta">
          Get started <span aria-hidden>→</span>
        </a>
      </section>

      <footer className="lp-foot">
        <span>◐ overlap</span>
        <span>Built for the Proofr founding full-stack internship take-home.</span>
      </footer>
    </div>
  )
}
