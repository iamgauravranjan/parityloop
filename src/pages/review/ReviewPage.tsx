import { useState } from 'react'
import { useParams } from 'react-router-dom'
import CodePanel from '../../components/CodePanel'
import DecisionButtons from '../../components/DecisionButtons'
import JobGate from '../../components/JobGate'
import type { components } from '../../api/types'
import type { Job } from '../../api/schemas'

const severityClasses: Record<components['schemas']['Trap']['severity'], string> = {
  low: 'bg-green-100 text-green-800',
  medium: 'bg-yellow-100 text-yellow-800',
  high: 'bg-red-100 text-red-800',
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

  return (
    <div className="space-y-8">
      {rulesNeedingReview.length > 0 && (
        <div className="rounded border border-yellow-200 bg-yellow-50 px-4 py-3 text-yellow-900">
          This job has rules that need review: {rulesNeedingReview.length}
        </div>
      )}
      <section className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <div className="space-y-2">
          <h2 className="text-lg font-semibold">COBOL</h2>
          <CodePanel
            language="cobol"
            code={job.cobol_source ?? ''}
            readOnly
            highlightLines={selectedRule?.cobol_lines ?? []}
            height="360px"
          />
        </div>
        <div className="space-y-2">
          <div className="flex items-center justify-between">
            <h2 className="text-lg font-semibold">Python</h2>
            {isEditing ? (
              <div className="flex gap-2">
                <button
                  type="button"
                  onClick={() => {
                    setPythonCode(editedCode)
                    setIsEditing(false)
                  }}
                  className="rounded bg-blue-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-blue-700"
                >
                  Done editing
                </button>
                <button
                  type="button"
                  onClick={() => setIsEditing(false)}
                  className="rounded border border-gray-300 px-3 py-1.5 text-sm font-medium hover:bg-gray-50"
                >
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
                className="rounded border border-gray-300 px-3 py-1.5 text-sm font-medium hover:bg-gray-50"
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
            height="360px"
          />
        </div>
      </section>

      <DecisionButtons
        jobId={job.job_id}
        review={job.review}
        editedCode={pythonCode !== (job.python_code ?? '') ? pythonCode : null}
      />

      <section className="space-y-3">
        <h2 className="text-lg font-semibold">Rules</h2>
        {rules.length === 0 ? (
          <p className="text-sm text-gray-500">No rules to review.</p>
        ) : (
          <div className="space-y-2">
            {rules.map((rule) => {
              const isSelected = rule.id === selectedRuleId
              return (
                <button
                  key={rule.id}
                  data-testid={`rule-${rule.id}`}
                  type="button"
                  aria-pressed={isSelected}
                  onClick={() => setSelectedRuleId(rule.id)}
                  className={`block w-full rounded border p-3 text-left ${
                    isSelected ? 'border-blue-500 bg-blue-50' : 'border-gray-200 hover:bg-gray-50'
                  }`}
                >
                  <span className="flex flex-wrap items-center gap-2">
                    <span className="font-medium">{rule.id}</span>
                    <span>{rule.text}</span>
                    {rule.needs_review && (
                      <span className="rounded bg-yellow-100 px-2 py-0.5 text-xs font-medium text-yellow-800">
                        Needs review
                      </span>
                    )}
                  </span>
                  <span className="mt-1 block text-sm text-gray-600">
                    COBOL lines: {rule.cobol_lines.join(', ')}
                  </span>
                  {rule.needs_review && rule.reason && (
                    <span className="mt-1 block text-sm text-gray-700">{rule.reason}</span>
                  )}
                </button>
              )
            })}
          </div>
        )}
      </section>

      <section className="space-y-3">
        <h2 className="text-lg font-semibold">Traps</h2>
        {traps.length === 0 ? (
          <p className="text-sm text-gray-500">No traps detected.</p>
        ) : (
          <ul className="space-y-2">
            {traps.map((trap, index) => (
              <li
                key={`${trap.line}-${trap.type}-${index}`}
                className="flex flex-wrap items-center gap-2 rounded border border-gray-200 p-3"
              >
                <span>Line {trap.line}</span>
                <span>{trap.type}</span>
                <span
                  className={`rounded px-2 py-0.5 text-xs font-medium ${severityClasses[trap.severity]}`}
                >
                  {trap.severity}
                </span>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  )
}
