import type { ReactNode } from 'react'
import { Icon } from './icons'
import type { IconName } from './icons'
import { cx } from './styles'

type CardProps = { children: ReactNode; className?: string }

export function Card({ children, className }: CardProps) {
  return (
    <div className={cx('rounded-2xl border border-slate-200 bg-white shadow-sm shadow-slate-200/60', className)}>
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
          <p className="mb-2 text-xs font-semibold uppercase tracking-wider text-indigo-600">{eyebrow}</p>
        ) : null}
        <h1 className="text-3xl font-bold tracking-tight text-slate-900">{title}</h1>
        {subtitle ? <p className="mt-2 max-w-3xl text-slate-600">{subtitle}</p> : null}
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
}

const toneClasses = {
  default: 'bg-indigo-50 text-indigo-600',
  good: 'bg-emerald-50 text-emerald-600',
  warn: 'bg-amber-50 text-amber-600',
  bad: 'bg-rose-50 text-rose-600',
}

export function StatTile({ icon, label, value, hint, tone = 'default' }: StatTileProps) {
  return (
    <Card className="p-5">
      <div className="flex items-center gap-3">
        <span className={cx('grid h-9 w-9 place-items-center rounded-xl', toneClasses[tone])}>
          <Icon name={icon} className="h-[18px] w-[18px]" />
        </span>
        <span className="text-sm font-medium text-slate-500">{label}</span>
      </div>
      <div className="mt-4 text-2xl font-bold tabular-nums tracking-tight text-slate-900">{value}</div>
      {hint ? <div className="mt-1 text-xs text-slate-500">{hint}</div> : null}
    </Card>
  )
}

type PillProps = { children: ReactNode; tone?: 'slate' | 'indigo' | 'emerald' | 'amber' | 'rose' | 'violet'; className?: string }

const pillTones = {
  slate: 'bg-slate-100 text-slate-700 ring-slate-200',
  indigo: 'bg-indigo-50 text-indigo-700 ring-indigo-200',
  emerald: 'bg-emerald-50 text-emerald-700 ring-emerald-200',
  amber: 'bg-amber-50 text-amber-800 ring-amber-200',
  rose: 'bg-rose-50 text-rose-700 ring-rose-200',
  violet: 'bg-violet-50 text-violet-700 ring-violet-200',
}

export function Pill({ children, tone = 'slate', className }: PillProps) {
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
