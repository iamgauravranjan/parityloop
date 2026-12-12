import { Link, useParams } from 'react-router-dom'
import { useJob } from '../../api/hooks'
import type { Attempt } from '../../api/schemas'
import { EmptyState } from '../../components/EmptyState'
import { ErrorState } from '../../components/ErrorState'
import { LoadingState } from '../../components/LoadingState'
import { StatusBadge } from '../../components/StatusBadge'
import { sumDecimals } from './sumDecimals'

function AttemptResult({ status }: { status: Attempt['status'] }) {
  const passed = status === 'passed'
  return (
    <span
      className={`inline-block rounded-full px-2.5 py-0.5 text-xs font-medium ${
        passed ? 'bg-green-100 text-green-800' : 'bg-red-100 text-red-800'
      }`}
    >
      {passed ? 'Passed' : 'Failed'}
    </span>
  )
}

export default function AttemptsPage() {
  const { jobId } = useParams()
  const job = useJob(jobId)
  const runLink = `/jobs/${encodeURIComponent(jobId ?? '')}`

  if (job.isPending) return <LoadingState label="Loading attempts..." />

  if (job.isError) {
    const final = job.error.code === 'NOT_FOUND' || job.error.code === 'TIMEOUT'
    return (
      <div className="mx-auto max-w-3xl">
        <h1 className="mb-4 text-2xl font-semibold">Attempts</h1>
        <ErrorState error={job.error} onRetry={final ? undefined : () => void job.refetch()} />
      </div>
    )
  }

  const data = job.data
  const attempts = [...(data.attempts ?? [])].sort((a, b) => a.n - b.n)

  if (data.status === 'queued' || data.status === 'running') {
    return (
      <div className="mx-auto max-w-3xl">
        <h1 className="text-2xl font-semibold">Attempts</h1>
        <LoadingState label="The run is still going. Attempts appear when it finishes." />
        <Link to={runLink} className="text-sm text-blue-700 underline">Back to the run</Link>
      </div>
    )
  }

  const passedAt = attempts.find((a) => a.status === 'passed')?.n
  const totalTokens = attempts.reduce((sum, a) => sum + a.tokens, 0)
  const totalSeconds = attempts.reduce((sum, a) => sum + a.seconds, 0)

  return (
    <div className="mx-auto max-w-3xl">
      <div className="flex items-center gap-3">
        <h1 className="text-2xl font-semibold">Attempts for {data.job_id}</h1>
        <StatusBadge status={data.status} />
      </div>
      <p className="mt-2 text-sm text-gray-600">
        Each attempt is a Python port checked against the COBOL outputs. When an attempt fails,
        the mismatches are fed back for the next attempt.
      </p>

      {attempts.length === 0 ? (
        <div className="mt-6">
          <EmptyState title="No attempts recorded" hint="This run has no repair loop history." />
        </div>
      ) : (
        <>
          <p className="mt-4 text-sm font-medium">
            {passedAt
              ? `Passed on attempt ${passedAt} of ${attempts.length}.`
              : `None of the ${attempts.length} attempts passed.`}
          </p>

          <table className="mt-4 w-full text-left text-sm">
            <thead className="border-b border-gray-200 text-gray-500">
              <tr>
                <th className="py-2 pr-4 font-medium">Attempt</th>
                <th className="py-2 pr-4 font-medium">Result</th>
                <th className="py-2 pr-4 text-right font-medium">Tokens</th>
                <th className="py-2 pr-4 text-right font-medium">Seconds</th>
                <th className="py-2 text-right font-medium">Cost (USD)</th>
              </tr>
            </thead>
            <tbody>
              {attempts.map((attempt) => (
                <tr key={attempt.n} className="border-b border-gray-100" data-testid="attempt-row">
                  <td className="py-2 pr-4">#{attempt.n}</td>
                  <td className="py-2 pr-4"><AttemptResult status={attempt.status} /></td>
                  <td className="py-2 pr-4 text-right tabular-nums">{attempt.tokens.toLocaleString()}</td>
                  <td className="py-2 pr-4 text-right tabular-nums">{attempt.seconds.toFixed(1)}</td>
                  <td className="py-2 text-right tabular-nums">{attempt.cost_usd}</td>
                </tr>
              ))}
            </tbody>
            <tfoot className="font-medium">
              <tr>
                <td className="py-2 pr-4" colSpan={2}>Total</td>
                <td className="py-2 pr-4 text-right tabular-nums">{totalTokens.toLocaleString()}</td>
                <td className="py-2 pr-4 text-right tabular-nums">{totalSeconds.toFixed(1)}</td>
                <td className="py-2 text-right tabular-nums">
                  {sumDecimals(attempts.map((a) => a.cost_usd))}
                </td>
              </tr>
            </tfoot>
          </table>

          <div className="mt-6 space-y-2">
            {attempts
              .filter((a) => a.python_code)
              .map((attempt) => (
                <details key={attempt.n} className="rounded border border-gray-200">
                  <summary className="cursor-pointer px-3 py-2 text-sm">
                    Python code from attempt {attempt.n}
                  </summary>
                  <pre className="overflow-x-auto bg-gray-900 p-3 text-xs text-gray-100">
                    {attempt.python_code}
                  </pre>
                </details>
              ))}
          </div>
        </>
      )}

      <Link to={runLink} className="mt-6 inline-block text-sm text-blue-700 underline">
        Back to the run
      </Link>
    </div>
  )
}
