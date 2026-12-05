import { useEffect, useState } from 'react'
import { api, type Profile } from '../api'
import '../landing.css'

const EMAIL = /^[^@\s]+@[^@\s]+\.[^@\s]+$/

export default function Start() {
  const [profile, setProfile] = useState<Profile | null>(null)
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    api
      .profile()
      .then((p) => {
        setProfile(p)
        setName(p.name)
        setEmail(p.email)
      })
      .catch((e: Error) => setError(e.message))
  }, [])

  const submit = async (e: { preventDefault: () => void }) => {
    e.preventDefault()
    if (!name.trim()) return setError('Add your first name. It signs your emails.')
    if (email && !EMAIL.test(email)) return setError("That email doesn't look right.")
    setBusy(true)
    setError(null)
    try {
      // Keep whatever is already saved; this step only sets the name and email.
      const current = profile ?? (await api.profile())
      await api.saveProfile({
        name: name.trim(),
        email: email.trim(),
        answers: current.answers,
        facts: current.facts.filter((f) => f.origin !== 'answer'),
      })
      window.location.hash = current.facts.length ? 'discover' : 'background'
    } catch (err) {
      setError((err as Error).message)
      setBusy(false)
    }
  }

  const returning = profile?.exists && profile.name

  return (
    <div className="st">
      <header className="st-head">
        <a href="#" className="st-logo" aria-label="Overlap home">
          <span className="lp-mark">◐</span> overlap
        </a>
      </header>
      <main className="st-main">
        <section className="st-card">
          <h1>{returning ? `Welcome back, ${profile.name.split(' ')[0]}` : "Let's get you set up"}</h1>
          <p className="st-sub">
            {returning
              ? 'Check your details and carry on where you left off.'
              : "Two details, then your CV. You'll see founders ranked for you in about a minute."}
          </p>
          <form onSubmit={submit} noValidate>
            <label className="st-field">
              <span className="sr-only">First name</span>
              <input autoFocus value={name} onChange={(e) => setName(e.target.value)} placeholder="First name" autoComplete="given-name" maxLength={80} />
            </label>
            <label className="st-field">
              <span className="sr-only">Email</span>
              <input
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="Email (optional, goes in your sign-off)"
                autoComplete="email"
                maxLength={120}
              />
            </label>
            {error && (
              <p className="st-error" role="alert">
                {error}
              </p>
            )}
            <button className="st-submit" disabled={busy}>
              {busy ? 'Saving…' : returning ? 'Continue' : 'Continue to your CV'}
            </button>
          </form>
          <div className="st-divider">
            <span>no account needed</span>
          </div>
          <ul className="st-points">
            <li>
              <span>🔒</span> Everything stays on this computer. There's no password and nothing to sign into.
            </li>
            <li>
              <span>✉</span> Nothing is ever emailed to a founder. Test sends go only to your own inbox.
            </li>
            <li>
              <span>↺</span> One click on “Reset profile” deletes everything.
            </li>
          </ul>
          <p className="st-alt">
            Just looking? <a href="#discover">Browse the founders</a> or <a href="#data">see the data</a>.
          </p>
        </section>
      </main>
    </div>
  )
}
