import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { useJob } from '../api/hooks'
import { ApiRequestError } from '../api/client'
import type { Job } from '../api/schemas'
import { CachedBanner } from './CachedBanner'
import { FallbackBanner } from './FallbackBanner'
import { ErrorState } from './ErrorState'
import { LoadingState } from './LoadingState'

type Props = {
  jobId: string | undefined
  // Rendered only once the job has finished with status 'done'.
  children: (job: Job) => ReactNode
}

// Loads a job and shows loading, error and still-running states, so pages only handle a finished job.
export default function JobGate({ jobId, children }: Props) {
  const job = useJob(jobId)
  const runLink = `/jobs/${encodeURIComponent(jobId ?? '')}`

  if (!jobId) return <ErrorState error={new Error('No job id in the address.')} />

  if (job.isPending) return <LoadingState label="Loading the job..." />

  if (job.isError) {
    // A missing or timed-out job will not come back by asking again.
    const final = job.error.code === 'NOT_FOUND' || job.error.code === 'TIMEOUT'
    return <ErrorState error={job.error} onRetry={final ? undefined : () => void job.refetch()} />
  }

  const data = job.data

  if (data.status === 'queued' || data.status === 'running') {
    return (
      <div>
        <LoadingState label="The run is still going. This page fills in when it finishes." />
        <Link to={runLink} className="text-sm text-orange-700 underline">Back to the run</Link>
      </div>
    )
  }

  if (data.status === 'failed') {
    const error = data.error
      ? new ApiRequestError(data.error.error.code, data.error.error.message, false, 0)
      : new Error('The run failed.')
    return <ErrorState error={error} />
  }

  return (
    <>
      <CachedBanner job={data} />
      <FallbackBanner job={data} />
      {children(data)}
    </>
  )
}
