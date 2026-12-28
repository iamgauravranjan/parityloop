import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import CodePanel from '../../components/CodePanel'
import DecisionButtons from '../../components/DecisionButtons'
import { Icon } from '../../components/icons'
import JobGate from '../../components/JobGate'
import { Card, PageHeader, Pill } from '../../components/ui'
import { buttonClasses, cx } from '../../components/styles'
import type { components } from '../../api/types'
import { isOffline } from '../../api/aiModel'
import type { Job } from '../../api/schemas'

const severityTone: Record<components['schemas']['Trap']['severity'], 'emerald' | 'amber' | 'rose'> = {
  low: 'emerald',
  medium: 'amber',
  high: 'rose',
}

export default function ReviewPage() {
  const { jobId } = useParams()
  return (
    <JobGate jobId={jobId}>
      {(job) => <ReviewContent key={job.job_id} job={job} />}
    </JobGate>
  )
}

function ReviewContent({ job }: { job: Job }) {
  const rules = job.rules ?? []
  const traps = job.traps ?? []
  const [pythonCode, setPythonCode] = useState(job.python_code ?? '')
  const [editedCode, setEditedCode] = useState(job.python_code ?? '')
  const [isEditing, setIsEditing] = useState(false)
  const [selectedRuleId, setSelectedRuleId] = useState<string | null>(null)
  const selectedRule = rules.find((rule) => rule.id === selectedRuleId)
  const rulesNeedingReview = rules.filter((rule) => rule.needs_review)
  const parity = job.parity
  const edited = pythonCode !== (job.python_code ?? '')

  return (
    <div className="space-y-8">
      <PageHeader
        eyebrow={`Run ${job.job_id}`}
        title="Human review"
        subtitle="Check the business rules Gemini found, compare the original with the port, then accept, edit or reject. Select a rule to highlight its COBOL lines."
        actions={
          parity ? (
            <Pill tone={parity.matched === parity.records ? 'emerald' : 'rose'} className="px-3 py-1 text-sm">
              <Icon name="scale" className="h-3.5 w-3.5" />
              {parity.matched}/{parity.records} test inputs matched
            </Pill>
          ) : null
        }
      />

      {rulesNeedingReview.length > 0 && (
        <div className="flex items-start gap-3 rounded-2xl border border-amber-200 bg-amber-50 px-5 py-4 text-amber-900">
          <Icon name="user" className="mt-0.5 h-5 w-5 shrink-0 text-amber-600" />
          <p>
            <span className="font-semibold">This job has rules that need review: {rulesNeedingReview.length}.</span>{' '}
            <span className="text-amber-800">They involve rounding, truncation or other behaviour a person should confirm.</span>
          </p>
        </div>
      )}

      <section className="grid grid-cols-1 gap-6 xl:grid-cols-2">
        <Card className="overflow-hidden">
          <div className="flex items-center justify-between border-b border-neutral-200 px-5 py-3">
            <div className="flex items-center gap-2">
              <h2 className="text-base font-semibold">COBOL</h2>
              <Pill>original</Pill>
            </div>
            {selectedRule ? (
              <span className="text-xs text-neutral-500">
                Showing {selectedRule.id}: lines {selectedRule.cobol_lines.join(', ')}
              </span>
            ) : null}
          </div>
          <CodePanel
            language="cobol"
            code={job.cobol_source ?? ''}
            readOnly
            highlightLines={selectedRule?.cobol_lines ?? []}
            height="440px"
          />
        </Card>
        <Card className="overflow-hidden">
          <div className="flex items-center justify-between border-b border-neutral-200 px-5 py-3">
            <div className="flex items-center gap-2">
              <h2 className="text-base font-semibold">Python</h2>
              {edited ? <Pill tone="amber">edited by you</Pill> : <Pill tone="orange">{isOffline(job.model) ? 'offline practice mode, not Gemini' : 'port by Gemini'}</Pill>}
            </div>
            {isEditing ? (
              <div className="flex gap-2">
                <button
                  type="button"
                  onClick={() => {
                    setPythonCode(editedCode)
                    setIsEditing(false)
                  }}
                  className={cx(buttonClasses.primary, 'px-3 py-1.5')}
                >
                  Done editing
                </button>
                <button type="button" onClick={() => setIsEditing(false)} className={cx(buttonClasses.secondary, 'px-3 py-1.5')}>
                  Cancel
                </button>
              </div>
            ) : (
              <button
                type="button"
                onClick={() => {
                  setEditedCode(pythonCode)
                  setIsEditing(true)
                }}
                className={cx(buttonClasses.secondary, 'px-3 py-1.5')}
              >
                Edit Python
              </button>
            )}
          </div>
          <CodePanel
            language="python"
            code={isEditing ? editedCode : pythonCode}
            readOnly={!isEditing}
            onChange={setEditedCode}
            height="440px"
          />
        </Card>
      </section>

      <DecisionButtons jobId={job.job_id} review={job.review} editedCode={edited ? pythonCode : null} />

      <div className="grid gap-6 xl:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
        <section className="space-y-3">
          <h2 className="text-lg font-semibold">Rules</h2>
          {rules.length === 0 ? (
            <p className="text-sm text-neutral-500">No rules to review.</p>
          ) : (
            <div className="space-y-2.5">
              {rules.map((rule) => {
                const isSelected = rule.id === selectedRuleId
                return (
                  <button
                    key={rule.id}
                    data-testid={`rule-${rule.id}`}
                    type="button"
                    aria-pressed={isSelected}
                    onClick={() => setSelectedRuleId(rule.id)}
                    className={cx(
                      'block w-full rounded-2xl border p-4 text-left transition',
                      isSelected
                        ? 'border-orange-500 bg-orange-50 ring-1 ring-orange-500'
                        : 'border-neutral-200 bg-white hover:border-orange-300 hover:shadow-sm',
                    )}
                  >
                    <span className="flex items-start gap-3">
                      <span className="grid h-7 min-w-7 place-items-center rounded-lg bg-neutral-900 px-1.5 font-mono text-xs font-semibold text-white">
                        {rule.id}
                      </span>
                      <span className="min-w-0 flex-1">
                        <span className="block text-neutral-900">{rule.text}</span>
                        <span className="mt-2 flex flex-wrap items-center gap-2">
                          <span className="font-mono text-xs text-neutral-500">
                            COBOL lines: {rule.cobol_lines.join(', ')}
                          </span>
                          {rule.needs_review && (
                            <span className="rounded-full bg-amber-100 px-2 py-0.5 text-xs font-semibold text-amber-800">
                              Needs review
                            </span>
                          )}
                        </span>
                        {rule.needs_review && rule.reason && (
                          <span className="mt-2 block rounded-lg bg-amber-50 px-3 py-2 text-sm text-amber-900">
                            {rule.reason}
                          </span>
                        )}
                      </span>
                    </span>
                  </button>
                )
              })}
            </div>
          )}
        </section>

        <section className="space-y-3">
          <div className="flex items-baseline justify-between">
            <h2 className="text-lg font-semibold">Traps</h2>
            <Link to={`/jobs/${job.job_id}/traps`} className="text-sm font-semibold text-orange-700 hover:underline">
              Open the scanner
            </Link>
          </div>
          {traps.length === 0 ? (
            <p className="text-sm text-neutral-500">No traps detected.</p>
          ) : (
            <Card>
              <ul className="divide-y divide-neutral-100">
                {traps.map((trap, index) => (
                  <li key={`${trap.line}-${trap.type}-${index}`} className="flex items-center gap-3 px-4 py-3">
                    <span className="grid h-8 w-8 shrink-0 place-items-center rounded-lg bg-neutral-100 text-neutral-600">
                      <Icon name="alert" className="h-4 w-4" />
                    </span>
                    <span className="min-w-0 flex-1">
                      <span className="block text-sm font-semibold text-neutral-900">{trap.type}</span>
                      <span className="block font-mono text-xs text-neutral-500">Line {trap.line}</span>
                    </span>
                    <Pill tone={severityTone[trap.severity]}>{trap.severity}</Pill>
                  </li>
                ))}
              </ul>
            </Card>
          )}
        </section>
      </div>
    </div>
  )
}
