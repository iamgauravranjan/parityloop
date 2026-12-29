import { ApiRequestError } from '../api/client'
import { Icon } from './icons'

const hints: Record<string, string> = {
  INVALID_INPUT: 'Check the input file format and upload it again.',
  COMPILE_ERROR: 'The COBOL file did not compile. Fix it and upload again.',
  GEMINI_RATE_LIMIT: 'The AI service is busy. Wait a moment and retry.',
  GEMINI_UNAVAILABLE: 'The AI service is unavailable right now. Try again soon.',
  TIMEOUT: 'The run took too long. Try a smaller input file.',
  NOT_FOUND: 'We could not find that job.',
  NOT_SIGNED_IN: 'Sign out and sign in again.',
  FORBIDDEN: 'Your own runs are under My runs.',
  NETWORK_ERROR: 'Cannot reach the server. Check that the backend is running.',
  INTERNAL_ERROR: 'This is a problem on our side, not in your files.',
  CONTRACT_MISMATCH: 'The server sent data in an unexpected format.',
}

// hint replaces the general advice for the error code; null shows none.
type Props = { error: unknown; onRetry?: () => void; hint?: string | null }

export function ErrorState({ error, onRetry, hint: ownHint }: Props) {
  const known = error instanceof ApiRequestError
  const code = known ? error.code : 'UNKNOWN_ERROR'
  const message = known ? error.message : 'Something went wrong.'
  // When Gemini cannot come back by waiting (daily quota, no key), a 'try again soon' hint would be wrong.
  const general = code.startsWith('GEMINI_') && known && !error.retryable ? undefined : hints[code]
  const hint = ownHint === undefined ? general : ownHint
  const canRetry = Boolean(onRetry) && (known ? error.retryable : true)

  return (
    <div role="alert" className="flex gap-4 rounded-2xl border border-rose-200 bg-rose-50 p-5 text-rose-900">
      <span className="grid h-9 w-9 shrink-0 place-items-center rounded-xl bg-rose-100 text-rose-600">
        <Icon name="alert" className="h-5 w-5" />
      </span>
      <div className="min-w-0">
        <p className="font-semibold">{message}</p>
        {hint ? <p className="mt-1 text-sm text-rose-800">{hint}</p> : null}
        <p className="mt-2 font-mono text-xs text-rose-600">Error code: {code}</p>
        {canRetry ? (
          <button
            type="button"
            onClick={onRetry}
            className="mt-3 inline-flex items-center gap-1.5 rounded-lg bg-rose-600 px-3 py-1.5 text-sm font-semibold text-white hover:bg-rose-500"
          >
            <Icon name="repair" className="h-4 w-4" />
            Retry
          </button>
        ) : null}
      </div>
    </div>
  )
}
