import type { StartedProgram } from '../api/schemas'
import { Pill } from './ui'

export default function StartedPrograms({ steps }: { steps: StartedProgram[] }) {
  return (
    <div className="overflow-x-auto">
      <table aria-label="What just ran" className="w-full text-left text-sm">
        <thead className="border-y border-neutral-200 bg-neutral-50 text-xs text-neutral-500">
          <tr>
            {['Step', 'Command', 'Started', 'Process ID', 'Took', 'Exit code'].map((heading) => (
              <th key={heading} className="px-5 py-2 font-medium whitespace-nowrap">{heading}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {steps.map((step) => (
            <tr key={step.label} data-testid="verify-step" className="border-b border-neutral-100 align-top">
              <td className="px-5 py-3 font-medium whitespace-nowrap">{step.label}</td>
              <td className="min-w-56 px-5 py-3 font-mono text-xs leading-5 break-words">{step.command}</td>
              <td className="px-5 py-3 whitespace-nowrap tabular-nums">{new Date(step.started_at).toLocaleTimeString()}</td>
              <td className="px-5 py-3 tabular-nums">{step.pid}</td>
              <td className="px-5 py-3 whitespace-nowrap tabular-nums">{step.seconds.toFixed(2)} s</td>
              <td className="px-5 py-3">
                <Pill tone={step.exit_code === 0 ? 'emerald' : 'rose'}>{step.exit_code ?? 'stopped'}</Pill>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
