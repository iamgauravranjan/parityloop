import type { ReactNode } from 'react'
import { Icon } from './icons'
import type { IconName } from './icons'
import { cx } from './styles'

type CardProps = { children: ReactNode; className?: string }

export function Card({ children, className }: CardProps) {
  return (
    <div className={cx('rounded-2xl border border-neutral-200 bg-white shadow-sm shadow-neutral-200/60', className)}>
      {children}
    </div>
  )
}

type PageHeaderProps = { eyebrow?: ReactNode; title: ReactNode; subtitle?: ReactNode; actions?: ReactNode }

export function PageHeader({ eyebrow, title, subtitle, actions }: PageHeaderProps) {
  return (
    <div className="mb-8 flex flex-wrap items-end justify-between gap-4">
      <div className="min-w-0">
        {eyebrow ? (
          <p className="mb-2 text-xs font-semibold uppercase tracking-wider text-orange-700">{eyebrow}</p>
        ) : null}
        <h1 className="text-3xl font-bold tracking-tight text-neutral-900">{title}</h1>
        {subtitle ? <p className="mt-2 max-w-3xl text-neutral-600">{subtitle}</p> : null}
      </div>
      {actions ? <div className="flex flex-wrap items-center gap-3">{actions}</div> : null}
    </div>
  )
}

type StatTileProps = {
  icon: IconName
  label: string
  value: ReactNode
  hint?: ReactNode
  tone?: 'default' | 'good' | 'warn' | 'bad'
  featured?: boolean // the one dark tile of a row
  bar?: number // 0 to 100, drawn under the value
}

const toneClasses = {
  default: 'bg-orange-50 text-orange-700',
  good: 'bg-emerald-50 text-emerald-600',
  warn: 'bg-amber-50 text-amber-600',
  bad: 'bg-rose-50 text-rose-600',
}

export function StatTile({ icon, label, value, hint, tone = 'default', featured = false, bar }: StatTileProps) {
  return (
    <Card className={cx('p-5', featured && 'border-neutral-950 bg-neutral-950!')}>
      <div className="flex items-center gap-3">
        <span
          className={cx(
            'grid h-9 w-9 place-items-center rounded-xl',
            featured ? 'bg-orange-500/20 text-orange-400' : toneClasses[tone],
          )}
        >
          <Icon name={icon} className="h-[18px] w-[18px]" />
        </span>
        <span className={cx('text-sm font-medium', featured ? 'text-neutral-300' : 'text-neutral-500')}>{label}</span>
      </div>
      <div className={cx('mt-4 text-2xl font-bold tabular-nums tracking-tight', featured ? 'text-white' : 'text-neutral-900')}>
        {value}
      </div>
      {bar === undefined ? null : (
        <div className="mt-3 h-1.5 overflow-hidden rounded-full bg-neutral-500/40" aria-hidden="true">
          <div
            className={cx('h-full rounded-full', tone === 'bad' ? 'bg-rose-500' : 'bg-orange-500')}
            style={{ width: `${bar}%` }}
          />
        </div>
      )}
      {hint ? <div className={cx('mt-1.5 text-xs', featured ? 'text-neutral-400' : 'text-neutral-500')}>{hint}</div> : null}
    </Card>
  )
}

type PillProps = { children: ReactNode; tone?: 'neutral' | 'orange' | 'emerald' | 'amber' | 'rose'; className?: string }

const pillTones = {
  neutral: 'bg-neutral-100 text-neutral-700 ring-neutral-200',
  orange: 'bg-orange-50 text-orange-700 ring-orange-200',
  emerald: 'bg-emerald-50 text-emerald-700 ring-emerald-200',
  amber: 'bg-amber-50 text-amber-800 ring-amber-200',
  rose: 'bg-rose-50 text-rose-700 ring-rose-200',
}

export function Pill({ children, tone = 'neutral', className }: PillProps) {
  return (
    <span
      className={cx(
        'inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ring-inset',
        pillTones[tone],
        className,
      )}
    >
      {children}
    </span>
  )
}
