import { useState } from 'react'
import { Link } from 'react-router-dom'
import { isOffline } from '../../api/aiModel'
import { useRuns } from '../../api/hooks'
import type { JobSummary } from '../../api/schemas'
import { useSession } from '../../auth/session'
import { ErrorState } from '../../components/ErrorState'
import { LoadingState } from '../../components/LoadingState'
import { buttonClasses } from '../../components/styles'
import { Card, PageHeader, Pill, StatTile } from '../../components/ui'
import { outcome, totals } from './summary'
import type { Outcome } from './summary'

const outcomePill: Record<Outcome, { label: string; tone: 'emerald' | 'amber' | 'rose' | 'neutral' }> = {
  verified: { label: 'All matched', tone: 'emerald' },
  mismatch: { label: 'Mismatches', tone: 'amber' },
  failed: { label: 'Failed', tone: 'rose' },
  running: { label: 'Running', tone: 'neutral' },
}

const decisionPill: Record<JobSummary['review_state'], { label: string; tone: 'emerald' | 'rose' | 'neutral' }> = {
  pending: { label: 'Waiting', tone: 'neutral' },
  accepted: { label: 'Accepted', tone: 'emerald' },
  edited: { label: 'Accepted with edits', tone: 'emerald' },
  rejected: { label: 'Rejected', tone: 'rose' },
}

const when = (iso?: string) =>
  iso ? new Date(iso).toLocaleString(undefined, { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' }) : ''

const cost = (value: number) => `$${value.toFixed(4)}`

function RunRow({ run, admin }: { run: JobSummary; admin: boolean }) {
  const result = outcomePill[outcome(run)]
  const decision = decisionPill[run.review_state]
  return (
    <tr className="border-t border-neutral-100 align-top">
      <td className="px-5 py-4">
        <Link to={`/jobs/${run.job_id}`} className="font-semibold text-neutral-900 underline-offset-4 hover:underline">
          {run.program}
        </Link>
        <p className="mt-0.5 text-xs text-neutral-500">{when(run.created_at)}</p>
      </td>
      {admin ? (
        <td className="px-5 py-4">{run.created_by ?? <span className="text-neutral-500">Not recorded</span>}</td>
      ) : null}
      <td className="px-5 py-4">
        <Pill tone={result.tone}>{result.label}</Pill>
        <p className="mt-1 max-w-64 text-xs text-neutral-500">
          {run.error ?? (run.records === undefined ? '' : `${run.matched} of ${run.records} records matched`)}
        </p>
      </td>
      <td className="px-5 py-4">
        {run.status === 'done' ? <Pill tone={decision.tone}>{decision.label}</Pill> : <span className="text-neutral-500">None</span>}
        {run.review_state === 'pending' ? null : (
          <p className="mt-1 text-xs text-neutral-500">
            {run.decided_by ? `by ${run.decided_by}, ` : ''}
            {when(run.decided_at)}
          </p>
        )}
      </td>
      {admin ? (
        <td className="px-5 py-4 text-right tabular-nums">
          {run.model && isOffline(run.model) ? (
            <span className="text-neutral-500">Offline practice</span>
          ) : (
            cost(Number(run.cost_usd ?? 0))
          )}
        </td>
      ) : null}
    </tr>
  )
}

export default function RunsPage() {
  const session = useSession()
  const admin = session?.role === 'admin'
  const runs = useRuns()
  const [person, setPerson] = useState('')
  const [result, setResult] = useState<Outcome | ''>('')

  const all = runs.data?.jobs ?? []
  const people = [...new Set(all.flatMap((run) => (run.created_by ? [run.created_by] : [])))].sort()
  const chosen = person ? all.filter((run) => run.created_by === person) : all
  const shown = result ? chosen.filter((run) => outcome(run) === result) : chosen
  const sum = totals(chosen)

  return (
    <>
      <PageHeader
        eyebrow={admin ? 'Admin view' : 'Developer view'}
        title={admin ? 'All runs' : 'My runs'}
        subtitle={admin ? 'Every conversion: who ran it, how it went and who approved it.' : `Conversions started by ${session?.name}.`}
        actions={
          <>
          {admin && people.length > 0 ? (
            <label className="flex items-center gap-2 text-sm font-medium text-neutral-600">
              Started by
              <select
                value={person}
                onChange={(event) => setPerson(event.target.value)}
                className="rounded-xl border border-neutral-300 bg-white px-3 py-2 text-neutral-900"
              >
                <option value="">Everyone</option>
                {people.map((name) => (
                  <option key={name}>{name}</option>
                ))}
              </select>
            </label>
          ) : null}
            <label className="flex items-center gap-2 text-sm font-medium text-neutral-600">
              Result
              <select
                value={result}
                onChange={(event) => setResult(event.target.value as Outcome | '')}
                className="rounded-xl border border-neutral-300 bg-white px-3 py-2 text-neutral-900"
              >
                <option value="">Any</option>
                {Object.entries(outcomePill).map(([value, pill]) => (
                  <option key={value} value={value}>
                    {pill.label}
                  </option>
                ))}
              </select>
            </label>
          </>
        }
      />

      {runs.isPending ? <LoadingState label="Loading runs" /> : null}
      {runs.isError ? <ErrorState error={runs.error} onRetry={() => void runs.refetch()} /> : null}

      {runs.data ? (
        <>
          <div className={`mb-6 grid gap-4 sm:grid-cols-2 ${admin ? 'xl:grid-cols-4' : 'xl:grid-cols-3'}`}>
            <StatTile
              featured
              icon="layers"
              label="Runs"
              value={sum.runs}
              hint={`${sum.verified} with every output matched`}
            />
            <StatTile icon="user" label="Waiting for a decision" value={sum.waiting} tone="warn" hint="Finished, not yet accepted or rejected" />
            <StatTile icon="alert" label="Mismatched or failed" value={sum.problems} tone={sum.problems ? 'bad' : 'good'} />
            {admin ? (
              <StatTile
                icon="coin"
                label="Gemini cost"
                value={cost(sum.geminiCost)}
                hint={`${sum.geminiRuns} Gemini ${sum.geminiRuns === 1 ? 'run' : 'runs'}, estimated from tokens. Offline practice is not counted.`}
              />
            ) : null}
          </div>

          {shown.length === 0 ? (
            <Card className="p-10 text-center">
              <p className="font-semibold">{all.length ? 'No runs match these filters' : 'No runs yet'}</p>
              <p className="mt-1 text-sm text-neutral-500">
                {all.length ? 'Choose another result or person above.' : 'Runs appear here as soon as they start.'}
              </p>
              <Link to="/" className={`${buttonClasses.primary} mt-5`}>
                Start a run
              </Link>
            </Card>
          ) : (
            <Card className="overflow-x-auto">
              <table className="w-full min-w-[40rem] text-left text-sm" aria-label={admin ? 'All runs' : 'My runs'}>
                <thead className="text-xs font-medium text-neutral-500">
                  <tr>
                    <th className="px-5 py-3 font-medium">Program</th>
                    {admin ? <th className="px-5 py-3 font-medium">Started by</th> : null}
                    <th className="px-5 py-3 font-medium">Result</th>
                    <th className="px-5 py-3 font-medium">Decision</th>
                    {admin ? <th className="px-5 py-3 text-right font-medium">Cost</th> : null}
                  </tr>
                </thead>
                <tbody>
                  {shown.map((run) => (
                    <RunRow key={run.job_id} run={run} admin={admin} />
                  ))}
                </tbody>
              </table>
            </Card>
          )}
        </>
      ) : null}
    </>
  )
}
