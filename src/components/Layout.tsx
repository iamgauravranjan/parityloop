import { NavLink, Outlet } from 'react-router-dom'

const demoJob = 'demo'

export default function Layout() {
  const linkClass = 'rounded px-3 py-2 text-sm text-gray-700 hover:bg-gray-100'

  return (
    <div className="min-h-screen bg-white">
      <nav className="border-b border-gray-200">
        <div className="mx-auto flex max-w-6xl items-center gap-2 px-4 py-3">
          <NavLink to="/" className={linkClass}>Upload</NavLink>
          <NavLink to={`/jobs/${demoJob}/review`} className={linkClass}>Review</NavLink>
          <NavLink to={`/jobs/${demoJob}/parity`} className={linkClass}>Parity</NavLink>
          <NavLink to={`/jobs/${demoJob}/attempts`} className={linkClass}>Attempts</NavLink>
          <NavLink to="/compare" className={linkClass}>Compare</NavLink>
        </div>
      </nav>
      <main className="mx-auto max-w-6xl px-4 py-8">
        <Outlet />
      </main>
    </div>
  )
}
