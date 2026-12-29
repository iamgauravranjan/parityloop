import { useQueryClient } from '@tanstack/react-query'
import { Link, NavLink, Outlet, useLocation, useMatch } from 'react-router-dom'
import { roleLabel, signOut, useSession } from '../auth/session'
import { AiBadge, AiBanner } from './AiStatus'
import ErrorBoundary from './ErrorBoundary'
import { Icon } from './icons'
import type { IconName } from './icons'
import Logo from './Logo'
import { cx } from './styles'

const jobPages: Array<{ path: string; label: string; icon: IconName }> = [
  { path: '', label: 'Overview', icon: 'layers' },
  { path: '/code', label: 'Code', icon: 'code' },
  { path: '/traps', label: 'Traps', icon: 'alert' },
  { path: '/logic', label: 'Logic', icon: 'queue' },
  { path: '/review', label: 'Review', icon: 'user' },
  { path: '/parity', label: 'Parity', icon: 'scale' },
  { path: '/attempts', label: 'Attempts', icon: 'repair' },
]

function NavItem({ to, label, icon, end }: { to: string; label: string; icon: IconName; end?: boolean }) {
  return (
    <NavLink
      to={to}
      end={end}
      className={({ isActive }) =>
        cx(
          'flex shrink-0 items-center gap-3 rounded-xl px-3 py-2 text-sm font-medium transition md:py-2.5',
          'focus-visible:outline-2 focus-visible:outline-orange-400',
          isActive ? 'bg-white/10 text-orange-400' : 'text-neutral-400 hover:bg-white/5 hover:text-white',
        )
      }
    >
      <Icon name={icon} className="h-[18px] w-[18px] shrink-0" />
      {label}
    </NavLink>
  )
}

export default function Layout() {
  const { pathname } = useLocation()
  const session = useSession()
  const queryClient = useQueryClient()
  // Job links show only on a job page and point at that job.
  const jobId = useMatch('/jobs/:jobId/*')?.params.jobId
  const jobBase = jobId ? `/jobs/${encodeURIComponent(jobId)}` : null

  return (
    <div className="min-h-screen bg-neutral-950 md:grid md:grid-cols-[13rem_minmax(0,1fr)] xl:grid-cols-[15rem_minmax(0,1fr)]">
      <aside className="flex min-w-0 flex-col px-3 pt-4 md:sticky md:top-0 md:h-screen md:overflow-y-auto md:py-5 xl:px-4">
        <Link to="/" className="flex shrink-0 items-center gap-2.5 px-2" aria-label="Home">
          <Logo />
          <span className="text-lg font-bold tracking-tight text-white">ParityLoop</span>
        </Link>

        {/* A column beside the page; on phones a row that scrolls sideways. */}
        <nav aria-label="Main" className="mt-4 flex gap-1 overflow-x-auto pb-2 [scrollbar-color:#525252_transparent] [scrollbar-width:thin] md:mt-8 md:flex-col md:overflow-visible">
          <NavItem to="/" end label="Upload" icon="upload" />
          <NavItem to="/runs" label={session?.role === 'admin' ? 'All runs' : 'My runs'} icon="table" />
          {session?.role === 'admin' ? <NavItem to="/activity" label="Activity" icon="clock" /> : null}
          <NavItem to={jobBase ? `${jobBase}/verify` : '/verify'} label="Verify new code" icon="shield" />
          <NavItem to={jobBase ? `${jobBase}/tests` : '/tests'} label="Test cases" icon="check" />
          <NavItem to="/compare" label="Compare" icon="chart" />
          {jobBase ? (
            <>
              <p className="mt-5 hidden px-3 pb-1 text-xs font-medium text-neutral-500 md:block">This run</p>
              {jobPages.map((page) => (
                <NavItem key={page.label} to={jobBase + page.path} end={page.path === ''} label={page.label} icon={page.icon} />
              ))}
            </>
          ) : null}
        </nav>

        <div className="mt-auto hidden rounded-2xl border border-white/10 bg-white/5 p-4 md:block">
          <Icon name="shield" className="h-5 w-5 text-orange-400" />
          <p className="mt-3 text-sm font-semibold text-white">Evidence, not proof</p>
          <p className="mt-1 text-xs leading-relaxed text-neutral-400">
            Results are verified on the test inputs you supply. They are not a proof of equivalence.
          </p>
        </div>
      </aside>

      <div className="flex min-w-0 flex-col px-2 pb-2 md:pl-0 md:pr-3 md:pb-3">
        <header className="flex min-h-16 flex-wrap items-center justify-between gap-3 px-3 py-3">
          <p className="min-w-0 truncate text-sm text-neutral-400">
            {jobId ? <span className="font-mono text-neutral-300">{jobId}</span> : 'Verified AI modernization of legacy code'}
          </p>
          <div className="flex flex-wrap items-center gap-3">
            <AiBadge />
            {pathname === '/' ? null : (
              <Link
                to="/"
                className="inline-flex items-center gap-1.5 rounded-xl bg-orange-500 px-3.5 py-2 text-sm font-semibold text-neutral-950 transition hover:bg-orange-400"
              >
                <Icon name="spark" className="h-4 w-4" />
                New run
              </Link>
            )}
            {session ? (
              <div className="flex items-center gap-3 border-l border-white/15 pl-3 text-sm">
                <p className="max-w-32 leading-tight" data-testid="signed-in-as">
                  <span className="block truncate font-semibold text-white">{session.name}</span>
                  <span className="block text-xs text-neutral-400">{roleLabel[session.role]}</span>
                </p>
                <button
                  type="button"
                  onClick={() => {
                    signOut()
                    queryClient.clear() // the next person must not see this one's runs
                  }}
                  className="rounded-lg px-2 py-1.5 font-medium whitespace-nowrap text-neutral-400 transition hover:bg-white/10 hover:text-white"
                >
                  Sign out
                </button>
              </div>
            ) : null}
          </div>
        </header>

        <div className="flex flex-1 flex-col rounded-3xl bg-neutral-50 text-neutral-900">
          <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-6 sm:px-6 xl:px-8 xl:py-8">
            <AiBanner />
            <ErrorBoundary key={pathname}>
              <Outlet />
            </ErrorBoundary>
          </main>
          <footer className="px-4 pb-5 text-xs text-neutral-500 sm:px-6 xl:px-8">
            <p>ParityLoop · CODERED'26 · Niveus Track 1, Verified AI Modernization of Legacy Code</p>
            <p className="mt-1 md:hidden">
              Results are verified on the test inputs you supply. They are not a proof of equivalence.
            </p>
          </footer>
        </div>
      </div>
    </div>
  )
}
