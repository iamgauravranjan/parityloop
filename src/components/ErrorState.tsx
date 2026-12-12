import { ApiRequestError } from "../api/client";

const hints: Record<string, string> = {
  INVALID_INPUT: "Check the input file format and upload it again.",
  COMPILE_ERROR: "The COBOL file did not compile. Fix it and upload again.",
  GEMINI_RATE_LIMIT: "The AI service is busy. Wait a moment and retry.",
  GEMINI_UNAVAILABLE: "The AI service is unavailable right now. Try again soon.",
  TIMEOUT: "The run took too long. Try a smaller input file.",
  NOT_FOUND: "We could not find that job.",
  NETWORK_ERROR: "Cannot reach the server. Check that the backend is running.",
  CONTRACT_MISMATCH: "The server sent data in an unexpected format.",
};

type Props = { error: unknown; onRetry?: () => void };

export function ErrorState({ error, onRetry }: Props) {
  const known = error instanceof ApiRequestError;
  const code = known ? error.code : "UNKNOWN_ERROR";
  const message = known ? error.message : "Something went wrong.";
  const hint = hints[code];
  const canRetry = Boolean(onRetry) && (known ? error.retryable : true);

  return (
    <div role="alert" className="rounded-lg border border-red-200 bg-red-50 p-4 text-red-900">
      <p className="font-semibold">{message}</p>
      {hint ? <p className="mt-1 text-sm">{hint}</p> : null}
      <p className="mt-2 text-xs text-red-700">Error code: {code}</p>
      {canRetry ? (
        <button
          type="button"
          onClick={onRetry}
          className="mt-3 rounded bg-red-700 px-3 py-1 text-sm text-white hover:bg-red-800"
        >
          Retry
        </button>
      ) : null}
    </div>
  );
}