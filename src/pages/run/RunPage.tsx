import { Link, useParams } from 'react-router-dom'
import { useJob } from '../../api/hooks'
import { ApiRequestError } from '../../api/client'
import type { Job } from '../../api/schemas'
import { ErrorState } from '../../components/ErrorState'
import { LoadingState } from '../../components/LoadingState'
import { StatusBadge } from '../../components/StatusBadge'

const linkClass = 'rounded border border-gray-300 px-3 py-2 text-sm hover:bg-gray-50'

function UploadAgainLink() {
  return (
    <Link to="/" className="mt-4 inline-block text-sm text-blue-700 underline">
      Upload another file
    </Link>
  )
}

function ResultSummary({ job }: { job: Job }) {
  const parity = job.parity
  const attempts = job.attempts ?? []
  const passed = attempts.at(-1)?.status === 'passed'
  const needsReview = (job.rules ?? []).filter((rule) => rule.needs_review).length

  return (
    <div className="mt-6 space-y-2 text-sm">
      {parity ? (
        passed && parity.matched === parity.records ? (
          <p className="text-green-800">
            Verified on {parity.records} test inputs: every output matched.
          </p>
        ) : (
          <p className="text-red-800">
            Outputs matched on {parity.matched} of {parity.records} test inputs.{' '}
            {parity.failures.length} mismatch{parity.failures.length === 1 ? '' : 'es'} need a look.
          </p>
        )
      ) : null}
      {attempts.length > 0 ? (
        <p className="text-gray-700">
          {attempts.length} attempt{attempts.length === 1 ? '' : 's'},{' '}
          {passed ? 'the last one passed.' : 'none passed.'}
        </p>
      ) : null}
      {needsReview > 0 ? (
        <p className="text-amber-700">
          {needsReview} rule{needsReview === 1 ? '' : 's'} flagged for human review.
        </p>
      ) : null}
      {job.review && job.review.state !== 'pending' ? (
        <p className="text-gray-700">Review decision: {job.review.state}.</p>
      ) : null}
    </div>
  )
}

export default function RunPage() {
  const { jobId } = useParams()
  const job = useJob(jobId)

  if (job.isPending) return <LoadingState label="Loading the run..." />

  if (job.isError) {
    // A missing or timed-out job will not come back by asking again: offer a new upload instead.
    const final = job.error.code === 'NOT_FOUND' || job.error.code === 'TIMEOUT'
    return (
      <div className="mx-auto max-w-2xl">
        <h1 className="mb-4 text-2xl font-semibold">Run {jobId}</h1>
        <ErrorState error={job.error} onRetry={final ? undefined : () => void job.refetch()} />
        <UploadAgainLink />
      </div>
    )
  }

  const data = job.data
  const base = `/jobs/${encodeURIComponent(data.job_id)}`

  return (
    <div className="mx-auto max-w-2xl">
      <div className="flex items-center gap-3">
        <h1 className="text-2xl font-semibold">Run {data.job_id}</h1>
        <StatusBadge status={data.status} />
      </div>
      {data.model ? <p className="mt-1 text-sm text-gray-500">Model: {data.model}</p> : null}

      {data.status === 'queued' ? (
        <LoadingState label="Waiting for a worker to pick up the run..." />
      ) : null}

      {data.status === 'running' ? (
        <LoadingState label="Porting to Python and comparing outputs..." />
      ) : null}

      {data.status === 'failed' ? (
        <div className="mt-6">
          <ErrorState
            error={
              data.error
                ? new ApiRequestError(
                    data.error.error.code,
                    data.error.error.message,
                    false,
                    0,
                  )
                : new Error('The run failed.')
            }
          />
          <UploadAgainLink />
        </div>
      ) : null}

      {data.status === 'done' ? (
        <>
          <ResultSummary job={data} />
          <nav className="mt-6 flex flex-wrap gap-2" aria-label="Run results">
            <Link to={`${base}/review`} className={linkClass}>Review</Link>
            <Link to={`${base}/parity`} className={linkClass}>Parity</Link>
            <Link to={`${base}/attempts`} className={linkClass}>Attempts</Link>
          </nav>
        </>
      ) : null}
    </div>
  )
}
