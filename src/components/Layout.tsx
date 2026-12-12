import { NavLink, Outlet, useMatch } from 'react-router-dom'

export default function Layout() {
  const linkClass = 'rounded px-3 py-2 text-sm text-gray-700 hover:bg-gray-100'
  // Job links show only on a job page and point at that job.
  const jobMatch = useMatch('/jobs/:jobId/*')
  const jobId = jobMatch?.params.jobId
  const jobBase = jobId ? `/jobs/${encodeURIComponent(jobId)}` : null

  return (
    <div className="min-h-screen bg-white">
      <nav className="border-b border-gray-200">
        <div className="mx-auto flex max-w-6xl items-center gap-2 px-4 py-3">
          <NavLink to="/" className={linkClass}>Upload</NavLink>
          {jobBase ? (
            <>
              <NavLink to={`${jobBase}/review`} className={linkClass}>Review</NavLink>
              <NavLink to={`${jobBase}/parity`} className={linkClass}>Parity</NavLink>
              <NavLink to={`${jobBase}/attempts`} className={linkClass}>Attempts</NavLink>
            </>
          ) : null}
          <NavLink to="/compare" className={linkClass}>Compare</NavLink>
        </div>
      </nav>
      <main className="mx-auto max-w-6xl px-4 py-8">
        <Outlet />
      </main>
    </div>
  )
}
