import { describe, expect, it } from 'vitest'
import type { JobSummary } from '../../api/schemas'
import { byPerson, outcome, totals } from './summary'

const run = (over: Partial<JobSummary>): JobSummary => ({
  job_id: 'j_1',
  status: 'done',
  program: 'CHEQUE',
  attempts: 1,
  cost_usd: '0.01',
  review_state: 'pending',
  records: 10,
  matched: 10,
  ...over,
})

describe('runs summary', () => {
  it('calls a run verified only when the generated tests matched too', () => {
    expect(outcome(run({}))).toBe('verified')
    expect(outcome(run({ generated_passed: false }))).toBe('mismatch')
    expect(outcome(run({ matched: 9 }))).toBe('mismatch')
    expect(outcome(run({ status: 'failed' }))).toBe('failed')
    expect(outcome(run({ status: 'running' }))).toBe('running')
  })

  it('leaves simulated offline costs out of the Gemini total', () => {
    const all = totals([
      run({ model: 'gemini-3.8-flash', created_by: 'Asha' }),
      run({ model: 'Offline practice mode (not Gemini)', created_by: 'asha', review_state: 'accepted' }),
      run({ status: 'failed' }),
    ])
    expect(all).toMatchObject({ runs: 3, people: 1, verified: 2, problems: 1, waiting: 1, geminiRuns: 1, geminiCost: 0.01 })
  })

  it('groups runs by person', () => {
    const people = byPerson([run({ created_by: 'Asha' }), run({}), run({ created_by: 'asha', matched: 1 })])
    expect(people.map((p) => [p.name, p.runs, p.problems])).toEqual([
      ['Asha', 2, 1],
      [undefined, 1, 0],
    ])
  })
})
