import { useState } from 'react'
import { useReviewJob } from '../api/hooks'
import type { Review } from '../api/schemas'
import { ErrorState } from './ErrorState'
import { Spinner } from './Spinner'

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

const buttonBase =
  'rounded px-4 py-2 text-sm font-medium disabled:cursor-not-allowed disabled:opacity-50'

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
    <section aria-label="Decision" className="space-y-3 rounded border border-gray-200 p-4">
      <div className="flex items-center gap-2">
        <h2 className="text-lg font-semibold">Decision</h2>
        <span data-testid="review-state" className="text-sm text-gray-600">
          {stateText[state]}
        </span>
      </div>

      <div className="flex flex-wrap items-center gap-2">
        {editedCode !== null ? (
          <button
            type="button"
            onClick={submitEdit}
            disabled={busy}
            className={`${buttonBase} bg-blue-600 text-white hover:bg-blue-700`}
          >
            Accept with edits
          </button>
        ) : (
          <button
            type="button"
            onClick={accept}
            disabled={busy}
            className={`${buttonBase} bg-green-700 text-white hover:bg-green-800`}
          >
            Accept
          </button>
        )}

        {confirmingReject ? (
          <>
            <span className="text-sm">Reject this port?</span>
            <button
              type="button"
              onClick={reject}
              disabled={busy}
              className={`${buttonBase} bg-red-700 text-white hover:bg-red-800`}
            >
              Yes, reject
            </button>
            <button
              type="button"
              onClick={() => setConfirmingReject(false)}
              className={`${buttonBase} border border-gray-300 hover:bg-gray-50`}
            >
              Cancel
            </button>
          </>
        ) : (
          <button
            type="button"
            onClick={() => setConfirmingReject(true)}
            disabled={busy}
            className={`${buttonBase} border border-red-300 text-red-800 hover:bg-red-50`}
          >
            Reject
          </button>
        )}

        {busy ? <Spinner /> : null}
      </div>

      {reviewJob.isError ? (
        <ErrorState error={reviewJob.error} onRetry={lastAction ?? undefined} />
      ) : null}
    </section>
  )
}
