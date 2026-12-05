import { useState } from 'react'
import { signInWithGoogle, startDemo } from '../auth'
import '../landing.css'

/** Shown instead of the app when the hosted build has no session. */
export default function SignIn() {
  const [busy, setBusy] = useState<'google' | 'demo' | null>(null)
  const [error, setError] = useState<string | null>(null)

  const run = async (which: 'google' | 'demo') => {
    setBusy(which)
    setError(null)
    const { error } = which === 'google' ? await signInWithGoogle() : await startDemo()
    if (error) {
      setError(which === 'demo' ? `Couldn't start a demo session: ${error.message}` : error.message)
      setBusy(null)
    }
  }

  return (
    <div className="st">
      <header className="st-head">
        <a href="#" className="st-logo" aria-label="Overlap home">
          <span className="lp-mark">◐</span> overlap
        </a>
      </header>
      <main className="st-main">
        <section className="st-card">
          <h1>Sign in to Overlap</h1>
          <p className="st-sub">Your CV, drafts and outreach are private to your account.</p>
          <button className="st-submit" disabled={busy !== null} onClick={() => run('google')}>
            {busy === 'google' ? 'Opening Google…' : 'Continue with Google'}
          </button>
          <div className="st-divider">
            <span>or</span>
          </div>
          <button className="st-submit st-secondary" disabled={busy !== null} onClick={() => run('demo')}>
            {busy === 'demo' ? 'Starting…' : 'Try it without an account'}
          </button>
          {error && (
            <p className="st-error" role="alert">
              {error}
            </p>
          )}
          <ul className="st-points">
            <li>
              <span>✉</span> Nothing is ever emailed to a founder. Test sends go only to your own confirmed email.
            </li>
            <li>
              <span>◌</span> Without an account, test emails stay in the app's outbox. You can keep your work by adding
              Google later.
            </li>
            <li>
              <span>↺</span> “Reset profile” deletes your CV and everything built from it.
            </li>
          </ul>
        </section>
      </main>
    </div>
  )
}
