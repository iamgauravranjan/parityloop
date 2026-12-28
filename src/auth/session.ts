import { useSyncExternalStore } from 'react'
import { z } from 'zod'

// A demo sign-in: a name and a role kept in this browser. Nothing is checked on the server,
// so the role changes what is shown, not what is allowed.
const sessionSchema = z.object({ name: z.string().trim().min(1).max(40), role: z.enum(['developer', 'admin']) })

export type Session = z.infer<typeof sessionSchema>
export type Role = Session['role']

export const SESSION_KEY = 'parityloop.session'

const listeners = new Set<() => void>()
let cached: { raw: string | null; session: Session | null } = { raw: null, session: null }

function read(): string | null {
  try {
    return localStorage.getItem(SESSION_KEY)
  } catch {
    return cached.raw // storage is blocked, or there is none: keep it for this page only
  }
}

export function parseSession(raw: string | null): Session | null {
  if (!raw) return null
  try {
    return sessionSchema.safeParse(JSON.parse(raw)).data ?? null
  } catch {
    return null
  }
}

export function getSession(): Session | null {
  const raw = read()
  if (raw !== cached.raw) cached = { raw, session: parseSession(raw) }
  return cached.session
}

function store(session: Session | null) {
  const raw = session ? JSON.stringify(session) : null
  cached = { raw, session }
  try {
    if (raw) localStorage.setItem(SESSION_KEY, raw)
    else localStorage.removeItem(SESSION_KEY)
  } catch {
    // Signed in until the page is reloaded.
  }
  listeners.forEach((listener) => listener())
}

export const signIn = (session: Session) => store(session)
export const signOut = () => store(null)

function subscribe(listener: () => void) {
  listeners.add(listener)
  window.addEventListener('storage', listener) // signed in or out in another tab
  return () => {
    listeners.delete(listener)
    window.removeEventListener('storage', listener)
  }
}

export const useSession = () => useSyncExternalStore(subscribe, getSession)

export const roleLabel: Record<Role, string> = { developer: 'Developer', admin: 'Admin' }
export const homePath: Record<Role, string> = { developer: '/', admin: '/runs' }
