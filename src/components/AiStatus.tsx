import { useHealth } from '../api/hooks'
import { Icon } from './icons'

const pill = 'inline-flex shrink-0 items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-medium'

export function AiBadge() {
  const health = useHealth()
  if (health.isPending) return null
  if (health.isError) {
    return (
      <span data-testid="ai-badge" className={`${pill} border-rose-400/40 bg-rose-500/15 text-rose-200`}>
        <Icon name="alert" className="h-3.5 w-3.5" />
        Backend not reachable
      </span>
    )
  }
  const { ai, ai_mode: mode } = health.data
  if (mode === 'gemini') {
    return (
      <span data-testid="ai-badge" title={ai} className={`${pill} border-white/10 bg-white/5 text-neutral-200`}>
        <Icon name="spark" className="h-3.5 w-3.5 text-orange-400" />
        Gemini {ai.replace(/^gemini-/, '')}
      </span>
    )
  }
  return (
    <span data-testid="ai-badge" className={`${pill} border-amber-400/40 bg-amber-500/15 text-amber-200`}>
      <Icon name="alert" className="h-3.5 w-3.5" />
      {mode === 'offline_fake' ? 'Offline practice mode' : 'No AI active'}
    </span>
  )
}

export function AiBanner() {
  const health = useHealth()
  if (!health.data) return null
  const { ai_mode: mode, cobc } = health.data
  const problems = [
    mode === 'offline_fake'
      ? 'Offline practice mode, not Gemini. Only the bundled samples can be converted; other programs will be refused.'
      : null,
    mode === 'unavailable' ? 'No AI is active on the server, so runs will fail until a Gemini API key is set.' : null,
    cobc ? null : 'GnuCOBOL is not installed on the server, so COBOL programs cannot be run.',
  ].filter((text) => text !== null)
  if (problems.length === 0) return null
  return (
    <div role="status" aria-label="Server status" className="mb-6 rounded-2xl border border-amber-300 bg-amber-100 text-amber-950">
      <div className="space-y-1 px-4 py-2.5 text-sm font-medium">
        {problems.map((text) => (
          <p key={text} className="flex items-center gap-2">
            <Icon name="alert" className="h-4 w-4 shrink-0" />
            {text}
          </p>
        ))}
      </div>
    </div>
  )
}
