import { Link, NavLink, Outlet, useMatch } from 'react-router-dom'
import { Icon } from './icons'
import Logo from './Logo'

function navClass({ isActive }: { isActive: boolean }) {
  return `rounded-lg px-3 py-1.5 text-sm font-medium transition ${
    isActive ? 'bg-white/10 text-white' : 'text-slate-300 hover:bg-white/5 hover:text-white'
  }`
}

export default function Layout() {
  // Job links show only on a job page and point at that job.
  const jobMatch = useMatch('/jobs/:jobId/*')
  const jobId = jobMatch?.params.jobId
  const jobBase = jobId ? `/jobs/${encodeURIComponent(jobId)}` : null

  return (
    <div className="flex min-h-screen flex-col">
      <header className="sticky top-0 z-30 border-b border-white/10 bg-slate-950/95 backdrop-blur">
        <div className="mx-auto flex h-16 max-w-7xl items-center gap-6 px-6">
          <Link to="/" className="flex shrink-0 items-center gap-2.5" aria-label="Home">
            <Logo />
            <span className="text-lg font-bold tracking-tight text-white">
              Parity<span className="text-indigo-300">Loop</span>
            </span>
          </Link>

          <nav className="flex min-w-0 flex-1 items-center gap-1 overflow-x-auto">
            <NavLink to="/" end className={navClass}>Upload</NavLink>
            {jobBase ? (
              <>
                <span className="mx-2 hidden h-5 w-px bg-white/15 sm:block" aria-hidden="true" />
                <span className="hidden font-mono text-xs text-slate-400 lg:block">{jobId}</span>
                <NavLink to={jobBase} end className={navClass}>Overview</NavLink>
                <NavLink to={`${jobBase}/review`} className={navClass}>Review</NavLink>
                <NavLink to={`${jobBase}/parity`} className={navClass}>Parity</NavLink>
                <NavLink to={`${jobBase}/attempts`} className={navClass}>Attempts</NavLink>
                <span className="mx-2 hidden h-5 w-px bg-white/15 sm:block" aria-hidden="true" />
              </>
            ) : null}
            <NavLink to="/compare" className={navClass}>Compare</NavLink>
          </nav>

          <span className="hidden items-center gap-1.5 rounded-full border border-white/10 bg-white/5 px-3 py-1 text-xs font-medium text-slate-200 md:inline-flex">
            <Icon name="spark" className="h-3.5 w-3.5 text-violet-300" />
            Powered by Gemini
          </span>
        </div>
      </header>

      <main className="mx-auto w-full max-w-7xl flex-1 px-6 py-10">
        <Outlet />
      </main>

      <footer className="border-t border-slate-200 bg-white">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3 px-6 py-5 text-xs text-slate-500">
          <span>ParityLoop · CODERED'26 · Niveus Track 1, Verified AI Modernization of Legacy Code</span>
          <span>
            Results are verified on the test inputs you supply: strong evidence, not a proof of equivalence.
          </span>
        </div>
      </footer>
    </div>
  )
}
