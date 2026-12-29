import type { Fallback, Job } from '../api/schemas'
import { Icon } from './icons'

function Notice({ fallback, what }: { fallback: Fallback; what: string }) {
  const offline = fallback.kind === 'offline'
  return (
    <div role="status" aria-label="Backup used" className="mb-6 flex items-start gap-4 rounded-2xl border border-amber-300 bg-amber-50 p-5 text-amber-950">
      <span className="shrink-0 rounded-lg bg-amber-500 px-2.5 py-1 text-xs font-bold uppercase tracking-wide text-white">
        {offline ? 'offline' : 'backup'}
      </span>
      <div className="min-w-0">
        <p className="flex items-center gap-2 font-semibold">
          <Icon name="alert" className="h-4 w-4 shrink-0 text-amber-600" />
          {offline ? `Switched to offline practice mode: ${what} code was not written by Gemini` : `Switched to the backup model, ${fallback.model}`}
        </p>
        <p className="mt-1 text-sm">
          {offline
            ? 'This is code we wrote by hand for the bundled samples. It was still run and compared with COBOL on your inputs. '
            : `It wrote ${what} code, at least in part, and the result was compared with COBOL as usual. `}
          Reason: {fallback.message}
        </p>
      </div>
    </div>
  )
}

// Shown on every page of a run in which the main Gemini model could not answer.
export function FallbackBanner({ job }: { job: Job }) {
  const python = job.fallback
  const java = job.java?.fallback
  if (python && java && python.kind === java.kind) return <Notice fallback={python} what="the Python and Java" />
  return (
    <>
      {python ? <Notice fallback={python} what="the Python" /> : null}
      {java ? <Notice fallback={java} what="the Java" /> : null}
    </>
  )
}
