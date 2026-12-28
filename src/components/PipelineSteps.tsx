import { Icon } from './icons'
import type { IconName } from './icons'
import { cx } from './styles'

export type StepState = 'done' | 'active' | 'todo' | 'failed' | 'skipped'

export type Step = { label: string; detail: string; icon: IconName; state: StepState }

const circle: Record<StepState, string> = {
  done: 'bg-emerald-500 text-white ring-emerald-100',
  active: 'bg-orange-500 text-white ring-orange-100',
  todo: 'bg-white text-neutral-400 ring-neutral-200',
  failed: 'bg-rose-500 text-white ring-rose-100',
  skipped: 'bg-neutral-100 text-neutral-400 ring-neutral-100',
}

const labelTone: Record<StepState, string> = {
  done: 'text-neutral-900',
  active: 'text-orange-700',
  todo: 'text-neutral-400',
  failed: 'text-rose-700',
  skipped: 'text-neutral-400',
}

export default function PipelineSteps({ steps }: { steps: Step[] }) {
  return (
    <ol className="grid gap-6 sm:grid-cols-2 xl:grid-cols-5 xl:gap-0">
      {steps.map((step, index) => {
        const icon: IconName = step.state === 'done' ? 'check' : step.state === 'failed' ? 'x' : step.icon
        const next = steps[index + 1]
        return (
          <li key={step.label} className="relative flex gap-3 xl:flex-col xl:items-center xl:text-center">
            {next ? (
              <span
                aria-hidden="true"
                className={cx(
                  'absolute left-[calc(50%+24px)] right-[calc(-50%+24px)] top-5 hidden h-0.5 rounded xl:block',
                  step.state === 'done' ? 'bg-emerald-400' : 'bg-neutral-200',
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
                <span className="absolute inset-0 animate-ping rounded-full bg-orange-400/40" aria-hidden="true" />
              ) : null}
              <Icon name={icon} className="relative h-5 w-5" />
            </span>
            <span className="xl:mt-3">
              <span className={cx('block text-sm font-semibold', labelTone[step.state])}>{step.label}</span>
              <span className="mt-0.5 block text-xs text-neutral-500 xl:px-3">{step.detail}</span>
            </span>
          </li>
        )
      })}
    </ol>
  )
}
