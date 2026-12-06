import { useEffect, useState } from 'react'
import { api, type Health } from './api'
import { ToastProvider } from './ui'
import Background from './pages/Background'
import Discover from './pages/Discover'
import Messages from './pages/Messages'
import Outreach from './pages/Outreach'
import Data from './pages/Data'
import Landing from './pages/Landing'
import Start from './pages/Start'
import SignIn from './pages/SignIn'
import { authEnabled, saveDemoWithGoogle, signOut, useSession } from './auth'

const PAGES = [
  { id: 'background', label: 'Background', hint: 'Your CV and goals' },
  { id: 'discover', label: 'Discover', hint: 'Founders ranked for you' },
  { id: 'messages', label: 'Messages', hint: 'Drafts and test sends' },
  { id: 'outreach', label: 'Outreach', hint: 'Pipeline and follow-ups' },
  { id: 'data', label: 'Data', hint: 'Startups and sources' },
] as const
type PageId = (typeof PAGES)[number]['id'] | 'home' | 'start'

/** Hash routes: #discover, #discover/12 (dossier open), #messages/3 (draft open). */
function useRoute(): [PageId, number | null, (page: PageId, id?: number | null) => void] {
  const parse = () => {
    const [page, id] = window.location.hash.replace('#', '').split('/')
    const known = PAGES.some((p) => p.id === page) || page === 'start' ? (page as PageId) : 'home'
    return [known, id ? Number(id) : null] as const
  }
  const [route, setRoute] = useState(parse)
  useEffect(() => {
    const on = () => setRoute(parse())
    window.addEventListener('hashchange', on)
    return () => window.removeEventListener('hashchange', on)
  }, [])
  const go = (page: PageId, id?: number | null) => {
    window.location.hash = id ? `${page}/${id}` : page
  }
  return [route[0], route[1], go]
}

export type Go = ReturnType<typeof useRoute>[2]

export default function App() {
  const [page, id, go] = useRoute()
  const session = useSession()
  const [health, setHealth] = useState<Health | null>(null)
  const [down, setDown] = useState(false)
  useEffect(() => {
    api
      .health()
      .then((h) => {
        setHealth(h)
        setDown(false)
      })
      .catch(() => setDown(true))
  }, [page])

  useEffect(() => {
    window.scrollTo(0, 0)
  }, [page])

  if (page === 'home') return <Landing />
  if (session === undefined) return null
  if (authEnabled && session === null) return <SignIn />
  if (page === 'start') return <Start />
  const demo = Boolean(session?.user.is_anonymous)
  const deleteAccount = async () => {
    const what = demo ? 'this demo session' : 'your account'
    if (!window.confirm(`Delete ${what} and everything in it: CV, facts, drafts, test emails and history? This can't be undone.`)) return
    try {
      await api.deleteAccount()
      await signOut()
    } catch (e) {
      window.alert(`Couldn't delete the account: ${(e as Error).message}`)
    }
  }

  return (
    <ToastProvider>
      <div className="layout">
        <nav className="sidebar" aria-label="Main">
          <a href="#" className="brand" title="Back to the home page">
            <span className="logo">◐</span> Overlap
          </a>
          <p className="tagline">Find the right founders. Start conversations worth having.</p>
          {PAGES.map((p) => (
            <a key={p.id} href={`#${p.id}`} className={`nav ${page === p.id ? 'active' : ''}`} aria-current={page === p.id ? 'page' : undefined}>
              <span>{p.label}</span>
              <small>{p.hint}</small>
            </a>
          ))}
          <div className="sidebar-foot">
            {session && (
              <div className="account">
                <span className="small muted">{demo ? 'Demo session (no account)' : session.user.email}</span>
                {demo && (
                  <button className="btn small" onClick={() => saveDemoWithGoogle()} title="Keep this work under your Google account">
                    Save with Google
                  </button>
                )}
                <button className="btn small ghost" onClick={() => signOut()}>
                  Sign out
                </button>
                <button className="btn small ghost danger" onClick={deleteAccount}>
                  Delete account
                </button>
              </div>
            )}
            {down && <span className="badge danger">Backend offline</span>}
            {health && (
              <>
                {health.test_inbox ? (
                  <span className="badge" title="Every message goes only to this address">
                    Test inbox: {health.test_inbox}
                  </span>
                ) : (
                  <span className="badge" title="Test sends go only to your own confirmed sign-in email">
                    {demo ? 'Test emails: kept in the outbox' : 'Test emails: to you only'}
                  </span>
                )}
                <span className="badge">Transport: {health.transport}</span>
                <span className="badge" title="Writes the emails; without it the template is used">
                  AI: {health.llm === 'off' ? 'off (template)' : health.llm}
                </span>
              </>
            )}
          </div>
        </nav>
        <main className="content">
          {page === 'background' && <Background go={go} />}
          {page === 'discover' && <Discover go={go} openId={id} />}
          {page === 'messages' && <Messages go={go} openId={id} />}
          {page === 'outreach' && <Outreach go={go} />}
          {page === 'data' && <Data />}
        </main>
      </div>
    </ToastProvider>
  )
}
