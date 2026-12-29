import { useNavigate } from 'react-router-dom'
import { useRuns } from '../api/hooks'
import { EmptyState } from './EmptyState'
import { ErrorState } from './ErrorState'
import { LoadingState } from './LoadingState'
import { Card } from './ui'

export default function PickRun({ page, question }: { page: string; question: string }) {
  const runs = useRuns()
  const navigate = useNavigate()
  if (runs.isPending) return <LoadingState label="Loading your runs..." />
  if (runs.isError) return <ErrorState error={runs.error} onRetry={() => void runs.refetch()} />
  const done = runs.data.jobs.filter((run) => run.status === 'done')
  if (!done.length) {
    return <EmptyState title="No finished runs yet" hint="Upload a COBOL program first. When the run finishes, you can choose it here." />
  }
  return (
    <Card className="max-w-2xl p-6">
      <label htmlFor="pick-run" className="text-sm font-semibold">{question}</label>
      <select
        id="pick-run"
        value=""
        onChange={(event) => void navigate(`/jobs/${encodeURIComponent(event.target.value)}/${page}`)}
        className="mt-2 w-full rounded-xl border border-neutral-300 bg-white px-3 py-2.5 text-sm"
      >
        <option value="" disabled>Choose a finished run</option>
        {done.map((run) => (
          <option key={run.job_id} value={run.job_id}>
            {[run.program, run.records ? `${run.records} records` : null, run.created_at ? new Date(run.created_at).toLocaleString() : null, run.job_id]
              .filter(Boolean)
              .join(' · ')}
          </option>
        ))}
      </select>
    </Card>
  )
}
