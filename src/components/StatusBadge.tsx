import type { JobStatus } from '../api/schemas'

const styles: Record<JobStatus, { badge: string; dot: string }> = {
  queued: { badge: 'bg-neutral-100 text-neutral-700 ring-neutral-200', dot: 'bg-neutral-400' },
  running: { badge: 'bg-orange-50 text-orange-700 ring-orange-200', dot: 'bg-orange-500 animate-pulse' },
  done: { badge: 'bg-emerald-50 text-emerald-700 ring-emerald-200', dot: 'bg-emerald-500' },
  failed: { badge: 'bg-rose-50 text-rose-700 ring-rose-200', dot: 'bg-rose-500' },
}

const labels: Record<JobStatus, string> = {
  queued: 'Queued',
  running: 'Running',
  done: 'Done',
  failed: 'Failed',
}

type Props = { status: JobStatus }

export function StatusBadge({ status }: Props) {
  return (
    <span
      data-testid="status-badge"
      className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-semibold ring-1 ring-inset ${styles[status].badge}`}
    >
      <span className={`h-1.5 w-1.5 rounded-full ${styles[status].dot}`} aria-hidden="true" />
      {labels[status]}
    </span>
  )
}
