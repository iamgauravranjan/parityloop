import { Link, Navigate } from 'react-router-dom'
import { useActivity, useRuns } from '../../api/hooks'
import type { Activity } from '../../api/schemas'
import { useSession } from '../../auth/session'
import { ErrorState } from '../../components/ErrorState'
import { LoadingState } from '../../components/LoadingState'
import { Card, PageHeader, Pill } from '../../components/ui'
import { byPerson } from '../runs/summary'

const actionPill: Record<Activity['action'], { label: string; tone: 'neutral' | 'emerald' | 'rose' }> = {
  started: { label: 'Started', tone: 'neutral' },
  finished: { label: 'Finished', tone: 'neutral' },
  failed: { label: 'Failed', tone: 'rose' },
  accepted: { label: 'Accepted', tone: 'emerald' },
  accepted_with_edits: { label: 'Accepted with edits', tone: 'emerald' },
  rejected: { label: 'Rejected', tone: 'rose' },
}

const unknown = <span className="text-neutral-500">Not recorded</span>

function Activities() {
  const activity = useActivity()
  if (activity.isPending) return <LoadingState label="Loading activity" />
  if (activity.isError) return <ErrorState error={activity.error} onRetry={() => void activity.refetch()} />
  return (
    <Card className="overflow-x-auto">
      <table className="w-full min-w-[36rem] text-left text-sm" aria-label="Activity">
        <thead className="text-xs text-neutral-500">
          <tr>
            {['When', 'Person', 'What happened', 'Program'].map((title) => (
              <th key={title} className="px-5 py-3 font-medium">{title}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {activity.data.activity.map((item, index) => (
            <tr key={`${item.job_id}-${item.action}-${index}`} className="border-t border-neutral-100">
              <td className="px-5 py-3 whitespace-nowrap text-neutral-600">{new Date(item.at).toLocaleString()}</td>
              <td className="px-5 py-3">{item.person ?? unknown}</td>
              <td className="px-5 py-3"><Pill tone={actionPill[item.action].tone}>{actionPill[item.action].label}</Pill></td>
              <td className="px-5 py-3">
                <Link to={`/jobs/${item.job_id}`} className="font-semibold underline-offset-4 hover:underline">{item.program}</Link>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </Card>
  )
}

function People() {
  const runs = useRuns()
  if (!runs.data) return null
  return (
    <Card className="overflow-x-auto">
      <table className="w-full min-w-[36rem] text-left text-sm" aria-label="People">
        <thead className="text-xs text-neutral-500">
          <tr>
            <th className="px-5 py-3 font-medium">Person</th>
            {['Runs', 'All matched', 'Mismatched or failed', 'Waiting for a decision', 'Gemini cost'].map((title) => (
              <th key={title} className="px-5 py-3 text-right font-medium">{title}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {byPerson(runs.data.jobs).map((person) => (
            <tr key={person.name ?? ''} className="border-t border-neutral-100 tabular-nums">
              <td className="px-5 py-3 font-semibold">{person.name ?? unknown}</td>
              {[person.runs, person.verified, person.problems, person.waiting].map((value, index) => (
                <td key={index} className="px-5 py-3 text-right">{value}</td>
              ))}
              <td className="px-5 py-3 text-right">${person.geminiCost.toFixed(4)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </Card>
  )
}

export default function ActivityPage() {
  if (useSession()?.role !== 'admin') return <Navigate to="/runs" replace />
  return (
    <>
      <PageHeader eyebrow="Admin view" title="Activity" subtitle="Who ran what, and every decision that was made." />
      <h2 className="mb-3 text-lg font-semibold">People</h2>
      <People />
      <h2 className="mt-8 mb-3 text-lg font-semibold">History</h2>
      <Activities />
    </>
  )
}
