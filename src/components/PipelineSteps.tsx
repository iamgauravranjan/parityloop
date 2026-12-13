import { Icon } from './icons'
import type { IconName } from './icons'
import { cx } from './styles'

export type StepState = 'done' | 'active' | 'todo' | 'failed' | 'skipped'

export type Step = { label: string; detail: string; icon: IconName; state: StepState }

const circle: Record<StepState, string> = {
  done: 'bg-emerald-500 text-white ring-emerald-100',
  active: 'bg-indigo-600 text-white ring-indigo-100',
  todo: 'bg-white text-slate-400 ring-slate-200',
  failed: 'bg-rose-500 text-white ring-rose-100',
  skipped: 'bg-slate-100 text-slate-400 ring-slate-100',
}

const labelTone: Record<StepState, string> = {
  done: 'text-slate-900',
  active: 'text-indigo-700',
  todo: 'text-slate-400',
  failed: 'text-rose-700',
  skipped: 'text-slate-400',
}

export default function PipelineSteps({ steps }: { steps: Step[] }) {
  return (
    <ol className="grid gap-6 sm:grid-cols-2 lg:grid-cols-5 lg:gap-0">
      {steps.map((step, index) => {
        const icon: IconName = step.state === 'done' ? 'check' : step.state === 'failed' ? 'x' : step.icon
        const next = steps[index + 1]
        return (
          <li key={step.label} className="relative flex gap-3 lg:flex-col lg:items-center lg:text-center">
            {next ? (
              <span
                aria-hidden="true"
                className={cx(
                  'absolute left-[calc(50%+24px)] right-[calc(-50%+24px)] top-5 hidden h-0.5 rounded lg:block',
                  step.state === 'done' ? 'bg-emerald-400' : 'bg-slate-200',
                )}
              />
            ) : null}
            <span
              className={cx(
                'relative grid h-10 w-10 shrink-0 place-items-center rounded-full ring-4',
                circle[step.state],
              )}
            >
              {step.state === 'active' ? (
                <span className="absolute inset-0 animate-ping rounded-full bg-indigo-400/40" aria-hidden="true" />
              ) : null}
              <Icon name={icon} className="relative h-5 w-5" />
            </span>
            <span className="lg:mt-3">
              <span className={cx('block text-sm font-semibold', labelTone[step.state])}>{step.label}</span>
              <span className="mt-0.5 block text-xs text-slate-500 lg:px-3">{step.detail}</span>
            </span>
          </li>
        )
      })}
    </ol>
  )
}
