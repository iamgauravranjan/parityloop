import type { Job } from '../api/schemas'
import { Icon } from './icons'

// Shown on every page of a run that used a saved port because Gemini failed.
export function CachedBanner({ job }: { job: Job }) {
  const cached = job.cached ?? job.java?.cached
  if (!cached) return null
  const what = job.cached ? 'port' : 'Java port'
  return (
    <div role="status" aria-label="Cached result" className="mb-6 flex items-start gap-4 rounded-2xl border border-amber-300 bg-amber-50 p-5 text-amber-950">
      <span className="rounded-lg bg-amber-500 px-2.5 py-1 text-xs font-bold uppercase tracking-wide text-white">cached</span>
      <div className="min-w-0">
        <p className="flex items-center gap-2 font-semibold">
          <Icon name="alert" className="h-4 w-4 shrink-0 text-amber-600" />
          No live Gemini answer in this run: {cached.message}
        </p>
        <p className="mt-1 text-sm">
          This is the {what} {cached.model} made of the same program on {new Date(cached.saved_at).toLocaleString()}. Only
          the code is cached: it was run and compared again just now, on the inputs you uploaded.
        </p>
      </div>
    </div>
  )
}
