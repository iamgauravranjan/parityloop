import { useState } from 'react'
import { Navigate, useLocation } from 'react-router-dom'
import { homePath, roleLabel, signIn, useSession } from '../../auth/session'
import type { Role } from '../../auth/session'
import { Icon } from '../../components/icons'
import type { IconName } from '../../components/icons'
import Logo from '../../components/Logo'
import { cx } from '../../components/styles'

const roles: Array<{ role: Role; icon: IconName; text: string }> = [
  { role: 'developer', icon: 'code', text: 'Convert COBOL, fix it and follow your own runs.' },
  { role: 'admin', icon: 'shield', text: 'See every run: who made it, who approved it, failures and cost.' },
]

export default function LoginPage() {
  const session = useSession()
  const from = (useLocation().state as { from?: string } | null)?.from
  const [name, setName] = useState('')
  const [role, setRole] = useState<Role>('developer')

  if (session) return <Navigate to={from && from !== '/' ? from : homePath[session.role]} replace />

  return (
    <div className="grid min-h-screen bg-neutral-950 p-2 md:p-3 lg:grid-cols-2">
      <section className="flex flex-col px-5 py-6 text-white lg:p-12">
        <div className="flex items-center gap-2.5">
          <Logo />
          <span className="text-lg font-bold tracking-tight">ParityLoop</span>
        </div>
        <div className="my-auto hidden max-w-lg lg:block">
          <p className="text-4xl leading-tight font-bold tracking-tight">
            We know where COBOL hides money bugs. <span className="text-orange-400">We test those spots first.</span>
          </p>
          <p className="mt-5 text-neutral-400">
            COBOL in, Python and Java out. Both run on the same records, every field is compared, and a person decides.
          </p>
        </div>
      </section>

      <main className="grid place-items-center rounded-3xl bg-neutral-50 px-4 py-10 text-neutral-900 sm:px-8">
        <form
          className="w-full max-w-md"
          onSubmit={(event) => {
            event.preventDefault()
            if (name.trim()) signIn({ name: name.trim(), role })
          }}
        >
          <h1 className="text-3xl font-bold tracking-tight">Sign in</h1>
          <p className="mt-2 text-neutral-600">Choose how you want to use ParityLoop.</p>

          <label htmlFor="name" className="mt-8 block text-sm font-semibold">
            Your name
          </label>
          <input
            id="name"
            value={name}
            onChange={(event) => setName(event.target.value)}
            maxLength={40}
            required
            autoFocus
            autoComplete="off"
            className="mt-2 w-full rounded-xl border border-neutral-300 bg-white px-4 py-3 outline-none focus:border-orange-500 focus:ring-2 focus:ring-orange-200"
          />

          <fieldset className="mt-6">
            <legend className="text-sm font-semibold">Role</legend>
            <div className="mt-2 grid gap-3 sm:grid-cols-2">
              {roles.map((item) => (
                <label
                  key={item.role}
                  className={cx(
                    'cursor-pointer rounded-2xl border bg-white p-4 transition has-focus-visible:ring-2 has-focus-visible:ring-orange-400',
                    role === item.role ? 'border-orange-500 ring-1 ring-orange-500' : 'border-neutral-200 hover:border-neutral-400',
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
                  <span className="grid h-9 w-9 place-items-center rounded-xl bg-orange-50 text-orange-700">
                    <Icon name={item.icon} className="h-[18px] w-[18px]" />
                  </span>
                  <span className="mt-3 block font-semibold">{roleLabel[item.role]}</span>
                  <span id={`${item.role}-text`} className="mt-1 block text-sm text-neutral-600">
                    {item.text}
                  </span>
                </label>
              ))}
            </div>
          </fieldset>

          <button
            type="submit"
            disabled={!name.trim()}
            className="mt-6 w-full rounded-xl bg-orange-500 px-5 py-3 font-semibold text-neutral-950 transition hover:bg-orange-400 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-orange-600 disabled:cursor-not-allowed disabled:bg-neutral-200 disabled:text-neutral-500"
          >
            Continue as {roleLabel[role]}
          </button>
          <p className="mt-4 text-xs text-neutral-500">
            Demo sign-in: there is no password, and names are not checked. A bank would connect its own staff sign-in here.
          </p>
        </form>
      </main>
    </div>
  )
}
