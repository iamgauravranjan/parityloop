import { useState } from 'react'
import CodePanel from '../../components/CodePanel'
import type { components } from '../../api/types'
import { sampleJob } from './sampleJob'

const severityClasses: Record<components['schemas']['Trap']['severity'], string> = {
  low: 'bg-green-100 text-green-800',
  medium: 'bg-yellow-100 text-yellow-800',
  high: 'bg-red-100 text-red-800',
}

export default function ReviewPage() {
  const job = sampleJob
  const rules = job.rules ?? []
  const traps = job.traps ?? []
  const [selectedRuleId, setSelectedRuleId] = useState<string | null>(null)
  const selectedRule = rules.find((rule) => rule.id === selectedRuleId)

  return (
    <div className="space-y-8">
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
          <h2 className="text-lg font-semibold">Python</h2>
          <CodePanel language="python" code={job.python_code ?? ''} readOnly height="360px" />
        </div>
      </section>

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
