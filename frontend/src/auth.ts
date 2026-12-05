import { createClient, type Session, type SupabaseClient } from '@supabase/supabase-js'
import { useEffect, useState } from 'react'

const url = import.meta.env.VITE_SUPABASE_URL as string | undefined
const key = import.meta.env.VITE_SUPABASE_ANON_KEY as string | undefined

/** Hosted builds set these; a local build has no sign-in (one local user). */
export const supabase: SupabaseClient | null = url && key ? createClient(url, key) : null
export const authEnabled = supabase !== null

export async function accessToken(): Promise<string | null> {
  if (!supabase) return null
  const { data } = await supabase.auth.getSession()
  return data.session?.access_token ?? null
}

/** The current session; undefined while loading, null when signed out. */
export function useSession(): Session | null | undefined {
  const [session, setSession] = useState<Session | null | undefined>(authEnabled ? undefined : null)
  useEffect(() => {
    if (!supabase) return
    supabase.auth.getSession().then(({ data }) => setSession(data.session))
    const { data } = supabase.auth.onAuthStateChange((event, s) => {
      setSession(s)
      const next = sessionStorage.getItem(NEXT)
      if (s && next && (event === 'SIGNED_IN' || event === 'INITIAL_SESSION' || event === 'USER_UPDATED')) {
        sessionStorage.removeItem(NEXT)
        window.location.hash = next
      }
    })
    return () => data.subscription.unsubscribe()
  }, [])
  return session
}

const NEXT = 'overlap.after-sign-in'

// Supabase appends the session as "#access_token=…", so the return address can't carry our own "#page":
// that would leave two fragments and the session unread. The page to open is remembered here instead.
const back = () => {
  sessionStorage.setItem(NEXT, 'background')
  return `${window.location.origin}${window.location.pathname}`
}

export const signInWithGoogle = () =>
  supabase!.auth.signInWithOAuth({ provider: 'google', options: { redirectTo: back() } })

/** A demo session: real account row, no email. Test emails stay in the outbox. */
export const startDemo = () => supabase!.auth.signInAnonymously()

/** Keep a demo session's work by attaching Google to the same user. */
export const saveDemoWithGoogle = () =>
  supabase!.auth.linkIdentity({ provider: 'google', options: { redirectTo: back() } })

export const signOut = () => supabase!.auth.signOut()
