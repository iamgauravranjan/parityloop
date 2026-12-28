import { Link, useParams } from 'react-router-dom'
import { useJob } from '../../api/hooks'
import { useSession } from '../../auth/session'
import type { Attempt } from '../../api/schemas'
import { EmptyState } from '../../components/EmptyState'
import { ErrorState } from '../../components/ErrorState'
import { Icon } from '../../components/icons'
import { LoadingState } from '../../components/LoadingState'
import { StatusBadge } from '../../components/StatusBadge'
import { Card, PageHeader, StatTile } from '../../components/ui'
import { buttonClasses, cx } from '../../components/styles'
import { sumDecimals } from './sumDecimals'

function AttemptResult({ status }: { status: Attempt['status'] }) {
  const passed = status === 'passed'
  return (
    <span
      className={cx(
        'inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-semibold',
        passed ? 'bg-emerald-100 text-emerald-800' : 'bg-rose-100 text-rose-800',
      )}
    >
      <Icon name={passed ? 'check' : 'x'} className="h-3 w-3" strokeWidth={3} />
      {passed ? 'Passed' : 'Failed'}
    </span>
  )
}

export default function AttemptsPage() {
  const admin = useSession()?.role === 'admin'
  const { jobId } = useParams()
  const job = useJob(jobId)
  const runLink = `/jobs/${encodeURIComponent(jobId ?? '')}`

  if (job.isPending) return <LoadingState label="Loading attempts..." />

  if (job.isError) {
    const final = job.error.code === 'NOT_FOUND' || job.error.code === 'TIMEOUT'
    return (
      <div className="mx-auto max-w-3xl">
        <h1 className="mb-6 text-3xl font-bold tracking-tight">Attempts</h1>
        <ErrorState error={job.error} onRetry={final ? undefined : () => void job.refetch()} />
      </div>
    )
  }

  const data = job.data
  const attempts = [...(data.attempts ?? [])].sort((a, b) => a.n - b.n)

  if (data.status === 'queued' || data.status === 'running') {
    return (
      <div className="mx-auto max-w-3xl space-y-4">
        <h1 className="text-3xl font-bold tracking-tight">Attempts</h1>
        <LoadingState label="The run is still going. Attempts appear when it finishes." />
        <Link to={runLink} className={buttonClasses.secondary}>Back to the run</Link>
      </div>
    )
  }

  const passedAt = attempts.find((a) => a.status === 'passed')?.n
  const totalTokens = attempts.reduce((sum, a) => sum + a.tokens, 0)
  const totalSeconds = attempts.reduce((sum, a) => sum + a.seconds, 0)
  const totalCost = sumDecimals(attempts.map((a) => a.cost_usd))

  return (
    <div className="space-y-8">
      <PageHeader
        eyebrow={`Run ${data.job_id}`}
        title={
          <span className="flex flex-wrap items-center gap-3">
            Repair loop
            <StatusBadge status={data.status} />
          </span>
        }
        subtitle="Each attempt is a Python port checked against the COBOL outputs. When one fails, the mismatches are shrunk to the simplest failing inputs and fed back to Gemini for the next attempt."
      />

      {attempts.length === 0 ? (
        <EmptyState title="No attempts recorded" hint="This run has no repair loop history." />
      ) : (
        <>
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <StatTile
              icon={passedAt ? 'shield' : 'alert'}
              label="Outcome"
              value={passedAt ? `Attempt ${passedAt}` : 'No pass'}
              hint={
                passedAt
                  ? `Passed on attempt ${passedAt} of ${attempts.length}.`
                  : `None of the ${attempts.length} attempts passed.`
              }
              tone={passedAt ? 'good' : 'bad'}
            />
            <StatTile icon="hash" label="Tokens" value={totalTokens.toLocaleString()} hint="Across all attempts" />
            <StatTile icon="clock" label="Time" value={`${totalSeconds.toFixed(1)} s`} hint="Gemini plus both runs" />
            {admin ? <StatTile icon="coin" label="Cost" value={`$${totalCost}`} hint="Gemini API, USD" /> : null}
          </div>

          <section className="space-y-4">
            <h2 className="text-lg font-semibold">Timeline</h2>
            <ol className="relative space-y-4 border-l-2 border-neutral-200 pl-8">
              {attempts.map((attempt) => {
                const passed = attempt.status === 'passed'
                return (
                  <li key={attempt.n} className="relative">
                    <span
                      className={cx(
                        'absolute -left-[45px] top-4 grid h-8 w-8 place-items-center rounded-full text-xs font-bold text-white ring-4 ring-neutral-50',
                        passed ? 'bg-emerald-500' : 'bg-rose-500',
                      )}
                    >
                      {attempt.n}
                    </span>
                    <Card className="overflow-hidden">
                      <div className="flex flex-wrap items-center gap-x-6 gap-y-2 px-5 py-4">
                        <span className="font-semibold">
                          Attempt {attempt.n}
                          <span className="ml-2 text-sm font-normal text-neutral-500">
                            {attempt.n === 1 ? 'first port' : 'repair from shrunk failures'}
                          </span>
                        </span>
                        <AttemptResult status={attempt.status} />
                        <span className="ml-auto flex flex-wrap gap-x-5 gap-y-1 text-sm tabular-nums text-neutral-600">
                          <span>{attempt.tokens.toLocaleString()} tokens</span>
                          <span>{attempt.seconds.toFixed(1)} s</span>
                          {admin ? <span>${attempt.cost_usd}</span> : null}
                        </span>
                      </div>
                      {attempt.python_code ? (
                        <details className="group border-t border-neutral-100">
                          <summary className="flex cursor-pointer items-center gap-2 px-5 py-2.5 text-sm font-medium text-orange-700 hover:bg-neutral-50">
                            <Icon name="code" className="h-4 w-4" />
                            Python code from attempt {attempt.n}
                          </summary>
                          <pre className="max-h-96 overflow-auto bg-[#121212] p-4 font-mono text-xs leading-relaxed text-neutral-200">
                            {attempt.python_code}
                          </pre>
                        </details>
                      ) : null}
                    </Card>
                  </li>
                )
              })}
            </ol>
          </section>

          <section className="space-y-3">
            <h2 className="text-lg font-semibold">Summary table</h2>
            <Card className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="bg-neutral-50 text-xs uppercase tracking-wide text-neutral-500">
                  <tr>
                    <th className="px-5 py-3 font-semibold">Attempt</th>
                    <th className="px-5 py-3 font-semibold">Result</th>
                    <th className="px-5 py-3 text-right font-semibold">Tokens</th>
                    <th className="px-5 py-3 text-right font-semibold">Seconds</th>
                    {admin ? <th className="px-5 py-3 text-right font-semibold">Cost (USD)</th> : null}
                  </tr>
                </thead>
                <tbody className="divide-y divide-neutral-100">
                  {attempts.map((attempt) => (
                    <tr key={attempt.n} data-testid="attempt-row">
                      <td className="px-5 py-3 font-mono">#{attempt.n}</td>
                      <td className="px-5 py-3"><AttemptResult status={attempt.status} /></td>
                      <td className="px-5 py-3 text-right tabular-nums">{attempt.tokens.toLocaleString()}</td>
                      <td className="px-5 py-3 text-right tabular-nums">{attempt.seconds.toFixed(1)}</td>
                      {admin ? <td className="px-5 py-3 text-right tabular-nums">{attempt.cost_usd}</td> : null}
                    </tr>
                  ))}
                </tbody>
                <tfoot className="border-t border-neutral-200 bg-neutral-50 font-semibold">
                  <tr>
                    <td className="px-5 py-3" colSpan={2}>Total</td>
                    <td className="px-5 py-3 text-right tabular-nums">{totalTokens.toLocaleString()}</td>
                    <td className="px-5 py-3 text-right tabular-nums">{totalSeconds.toFixed(1)}</td>
                    {admin ? <td className="px-5 py-3 text-right tabular-nums">{totalCost}</td> : null}
                  </tr>
                </tfoot>
              </table>
            </Card>
          </section>
        </>
      )}

      <Link to={runLink} className={buttonClasses.secondary}>Back to the run</Link>
    </div>
  )
}
