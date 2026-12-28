import { useState } from 'react'
import { Navigate, useLocation } from 'react-router-dom'
import { homePath, roleLabel, signIn, useSession } from '../../auth/session'
import type { Role } from '../../auth/session'
import { Icon } from '../../components/icons'
import type { IconName } from '../../components/icons'
import Logo from '../../components/Logo'
import { cx } from '../../components/styles'

const roles: Array<{ role: Role; icon: IconName; text: string }> = [
  { role: 'developer', icon: 'code', text: 'Convert COBOL and follow your own runs.' },
  { role: 'admin', icon: 'shield', text: 'See all runs, approvals, failures and cost.' },
]

// Rings with a crisp outer edge that fade towards their centre, cut off by the panel.
const ringMask = 'radial-gradient(closest-side, transparent 42%, rgb(0 0 0 / 0.55) 68%, #000 88%, #000 99.5%, transparent 100%)'
const openRight =
  'conic-gradient(#e3a9c6, rgb(240 205 210 / 0.5) 35deg, transparent 75deg, transparent 145deg, rgb(150 145 215 / 0.55) 195deg, #5a5bb8 245deg, #3f55b0 275deg, #2f8fc0 305deg, #a9a6cf 335deg, #e3a9c6)'
const openLeft =
  'conic-gradient(rgb(165 160 215 / 0.6), #5560b5 45deg, #3a50ab 68deg, #2f8fc0 90deg, #dba3c3 125deg, rgb(240 200 208 / 0.5) 165deg, transparent 200deg, transparent 300deg, rgb(165 160 215 / 0.6))'
const rings = [
  { left: '38%', top: '0%', width: '83%', background: openRight },
  { left: '-17%', top: '33%', width: '65%', background: openLeft },
  { left: '33%', top: '68%', width: '49%', background: openRight },
]

function Rings() {
  return (
    <div aria-hidden="true" className="relative hidden overflow-hidden rounded-[1.25rem] border border-neutral-200 bg-neutral-100 lg:block">
      {rings.map((ring) => (
        <div key={ring.top} className="absolute aspect-square rounded-full" style={{ ...ring, mask: ringMask }} />
      ))}
    </div>
  )
}

export default function LoginPage() {
  const session = useSession()
  const from = (useLocation().state as { from?: string } | null)?.from
  const [name, setName] = useState('')
  const [role, setRole] = useState<Role>('developer')

  if (session) return <Navigate to={from && from !== '/' ? from : homePath[session.role]} replace />

  return (
    <div className="grid min-h-screen place-items-center bg-neutral-200 p-3 text-neutral-900 sm:p-8">
      <div className="grid w-full max-w-6xl rounded-3xl bg-white p-1.5 shadow-xl shadow-neutral-400/20 lg:min-h-[min(46rem,calc(100vh-4rem))] lg:grid-cols-2">
        <main className="flex flex-col px-5 py-8 sm:px-10">
          <form
            className="m-auto w-full max-w-sm"
            onSubmit={(event) => {
              event.preventDefault()
              if (name.trim()) signIn({ name: name.trim(), role })
            }}
          >
            <div className="flex items-center gap-2.5">
              <Logo />
              <span className="text-xl font-bold tracking-tight">ParityLoop</span>
            </div>
            <h1 className="mt-10 text-2xl font-bold tracking-tight">Welcome!</h1>
            <p className="mt-2 text-sm text-neutral-600">Enter your name and choose a role to continue.</p>

            <label htmlFor="name" className="mt-8 block text-sm font-semibold">
              Your name
            </label>
            <div className="relative mt-2">
              <input
                id="name"
                value={name}
                onChange={(event) => setName(event.target.value)}
                maxLength={40}
                required
                autoFocus
                autoComplete="off"
                className="w-full rounded-lg border border-neutral-300 bg-white py-2.5 pr-10 pl-3 text-sm outline-none focus:border-blue-600 focus:ring-2 focus:ring-blue-100"
              />
              <Icon name="user" className="pointer-events-none absolute top-1/2 right-3 h-4 w-4 -translate-y-1/2 text-neutral-500" />
            </div>

            <fieldset className="mt-5">
              <legend className="text-sm font-semibold">Role</legend>
              <div className="mt-2 grid gap-2">
                {roles.map((item) => (
                  <label
                    key={item.role}
                    className={cx(
                      'flex cursor-pointer items-center gap-3 rounded-lg border px-3 py-2.5 transition has-focus-visible:ring-2 has-focus-visible:ring-blue-300',
                      role === item.role ? 'border-blue-600 bg-blue-50 ring-1 ring-blue-600' : 'border-neutral-300 hover:border-neutral-400',
                    )}
                  >
                    <input
                      type="radio"
                      name="role"
                      value={item.role}
                      checked={role === item.role}
                      onChange={() => setRole(item.role)}
                      className="sr-only"
                      aria-describedby={`${item.role}-text`}
                      aria-label={roleLabel[item.role]}
                    />
                    <Icon name={item.icon} className={cx('h-5 w-5 shrink-0', role === item.role ? 'text-blue-700' : 'text-neutral-500')} />
                    <span>
                      <span className="block text-sm font-semibold">{roleLabel[item.role]}</span>
                      <span id={`${item.role}-text`} className="block text-xs text-neutral-600">
                        {item.text}
                      </span>
                    </span>
                  </label>
                ))}
              </div>
            </fieldset>

            <button
              type="submit"
              disabled={!name.trim()}
              className="mt-6 w-full rounded-lg bg-[#2b32f5] px-5 py-3 text-sm font-semibold text-white transition hover:bg-[#1f25c9] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-700 disabled:cursor-not-allowed disabled:opacity-60"
            >
              Continue as {roleLabel[role]}
            </button>
            <p className="mt-3 text-xs text-neutral-500">
              Demo sign-in: no password, and names are not checked. A bank would connect its own staff sign-in here.
            </p>
          </form>
          <p className="mt-8 text-xs text-neutral-500">CODERED'26 · Niveus Track 1</p>
        </main>
        <Rings />
      </div>
    </div>
  )
}
