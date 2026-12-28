import { isOffline } from '../../api/aiModel'
import type { JobSummary } from '../../api/schemas'

export type Outcome = 'verified' | 'mismatch' | 'failed' | 'running'

export function outcome(run: JobSummary): Outcome {
  if (run.status === 'queued' || run.status === 'running') return 'running'
  if (run.status === 'failed' || run.records === undefined) return 'failed'
  return run.matched === run.records && run.generated_passed !== false ? 'verified' : 'mismatch'
}

export function totals(runs: JobSummary[]) {
  const outcomes = runs.map(outcome)
  // Offline practice runs carry simulated costs, so only real model runs count as money spent.
  const paid = runs.filter((run) => run.model && !isOffline(run.model))
  return {
    runs: runs.length,
    people: new Set(runs.flatMap((run) => (run.created_by ? [run.created_by.toLowerCase()] : []))).size,
    verified: outcomes.filter((o) => o === 'verified').length,
    problems: outcomes.filter((o) => o === 'mismatch' || o === 'failed').length,
    waiting: runs.filter((run) => run.status === 'done' && run.review_state === 'pending').length,
    geminiRuns: paid.length,
    geminiCost: paid.reduce((sum, run) => sum + Number(run.cost_usd ?? 0), 0),
  }
}

// One entry per person, most runs first. Names that differ only in capitals are the same person.
export function byPerson(runs: JobSummary[]) {
  const groups = new Map<string, JobSummary[]>()
  for (const run of runs) {
    const key = run.created_by?.toLowerCase() ?? ''
    groups.set(key, [...(groups.get(key) ?? []), run])
  }
  return [...groups.values()]
    .map((own) => ({ name: own[0].created_by, ...totals(own) }))
    .sort((a, b) => b.runs - a.runs)
}
