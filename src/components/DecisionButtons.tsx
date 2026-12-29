import { useState } from 'react'
import { useReviewJob } from '../api/hooks'
import type { Review } from '../api/schemas'
import { ErrorState } from './ErrorState'
import { Icon } from './icons'
import { Spinner } from './Spinner'
import { cx } from './styles'

type Props = {
  jobId: string
  // The decision already stored on the job, if any.
  review?: Review
  // Python code changed in the page's edit mode, or null when nothing was edited.
  editedCode?: string | null
  // Each runs after the server has stored that decision.
  onAccept?: () => void
  onReject?: () => void
  onEdit?: (code: string) => void
}

const stateText: Record<Review['state'], string> = {
  pending: 'No decision yet.',
  accepted: 'Accepted.',
  edited: 'Accepted with your edits.',
  rejected: 'Rejected.',
}

const stateTone: Record<Review['state'], string> = {
  pending: 'bg-neutral-100 text-neutral-600',
  accepted: 'bg-emerald-100 text-emerald-800',
  edited: 'bg-orange-100 text-orange-700',
  rejected: 'bg-rose-100 text-rose-800',
}

const buttonBase =
  'inline-flex items-center gap-2 rounded-xl px-4 py-2.5 text-sm font-semibold transition disabled:cursor-not-allowed disabled:opacity-50'

export default function DecisionButtons({
  jobId,
  review,
  editedCode = null,
  onAccept,
  onReject,
  onEdit,
}: Props) {
  const reviewJob = useReviewJob()
  const [confirmingReject, setConfirmingReject] = useState(false)
  const [lastAction, setLastAction] = useState<(() => void) | null>(null)
  const busy = reviewJob.isPending
  const { decided_at: decidedAt, decided_by: decidedBy } = reviewJob.data?.review ?? review ?? {}
  const state = reviewJob.data?.review?.state ?? review?.state ?? 'pending'

  function run(action: () => void) {
    setLastAction(() => action)
    action()
  }

  function accept() {
    run(() => reviewJob.mutate({ jobId, decision: 'accept' }, { onSuccess: () => onAccept?.() }))
  }

  function reject() {
    setConfirmingReject(false)
    run(() => reviewJob.mutate({ jobId, decision: 'reject' }, { onSuccess: () => onReject?.() }))
  }

  function submitEdit() {
    if (editedCode === null) return
    const code = editedCode
    run(() =>
      reviewJob.mutate(
        { jobId, decision: 'edit', editedCode: code },
        { onSuccess: () => onEdit?.(code) },
      ),
    )
  }

  return (
    <section
      aria-label="Decision"
      className="rounded-2xl border border-neutral-200 bg-white p-6 shadow-sm shadow-neutral-200/60"
    >
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-3">
            <h2 className="text-lg font-semibold">Decision</h2>
            <span
              data-testid="review-state"
              className={cx('rounded-full px-2.5 py-0.5 text-xs font-semibold', stateTone[state])}
            >
              {stateText[state]}
            </span>
            {decidedAt ? <span className="text-xs text-neutral-500">{decidedBy ? `by ${decidedBy}, ` : ''}{new Date(decidedAt).toLocaleString()}</span> : null}
          </div>
          <p className="mt-1 text-sm text-neutral-500">
            {editedCode !== null
              ? 'Your edit is re-run against the COBOL outputs on every test input before it is saved.'
              : 'The decision is stored with the run and its parity evidence.'}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {editedCode !== null ? (
            <button
              type="button"
              onClick={submitEdit}
              disabled={busy}
              className={`${buttonBase} bg-neutral-950 text-white shadow-sm hover:bg-neutral-800`}
            >
              <Icon name="check" className="h-4 w-4" />
              Accept with edits
            </button>
          ) : (
            <button
              type="button"
              onClick={accept}
              disabled={busy}
              className={`${buttonBase} bg-emerald-600 text-white shadow-sm shadow-emerald-600/30 hover:bg-emerald-500`}
            >
              <Icon name="check" className="h-4 w-4" />
              Accept
            </button>
          )}

          {confirmingReject ? (
            <>
              <span className="text-sm font-medium text-neutral-700">Reject this port?</span>
              <button
                type="button"
                onClick={reject}
                disabled={busy}
                className={`${buttonBase} bg-rose-600 text-white hover:bg-rose-500`}
              >
                Yes, reject
              </button>
              <button
                type="button"
                onClick={() => setConfirmingReject(false)}
                className={`${buttonBase} border border-neutral-300 bg-white text-neutral-700 hover:bg-neutral-50`}
              >
                Cancel
              </button>
            </>
          ) : (
            <button
              type="button"
              onClick={() => setConfirmingReject(true)}
              disabled={busy}
              className={`${buttonBase} border border-rose-200 bg-white text-rose-700 hover:bg-rose-50`}
            >
              <Icon name="x" className="h-4 w-4" />
              Reject
            </button>
          )}

          {busy ? <Spinner /> : null}
        </div>
      </div>

      {reviewJob.isError ? (
        <div className="mt-4">
          <ErrorState
            error={reviewJob.error}
            hint={reviewJob.error.code === 'INVALID_INPUT' ? null : undefined}
            onRetry={lastAction ?? undefined} />
        </div>
      ) : null}
    </section>
  )
}
