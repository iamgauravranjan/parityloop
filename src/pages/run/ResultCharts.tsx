import { useState } from 'react'
import {
  Area,
  CartesianGrid,
  Cell,
  ComposedChart,
  Line,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { useOutputs } from '../../api/hooks'
import type { Job } from '../../api/schemas'
import { cx } from '../../components/styles'
import { Card } from '../../components/ui'
import { amountFields, outputSeries } from './outputSeries'

const SHOWN = 40 // more records than this turn the lines into noise

export function ResultCharts({ job }: { job: Job }) {
  return (
    <div className="grid gap-4 xl:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
      <OutputChart job={job} />
      <ResultDonut job={job} />
    </div>
  )
}

function OutputChart({ job }: { job: Job }) {
  const outputs = useOutputs(job.job_id, job.java?.status)
  const [picked, setPicked] = useState<string | null>(null)
  const rows = outputs.data?.rows ?? []
  const names = amountFields(rows)
  const field = picked && names.includes(picked) ? picked : names[0]
  const points = field ? outputSeries(rows.slice(0, SHOWN), field) : []

  return (
    <Card className="min-w-0 p-6">
      <section aria-label="Output chart">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <h2 className="font-semibold">Output overview</h2>
            <p className="mt-1 text-sm text-neutral-500">
              {field
                ? `What each program printed, ${rows.length > SHOWN ? `first ${SHOWN} of ${rows.length}` : rows.length} records`
                : 'What each program printed'}
            </p>
          </div>
          {names.length > 1 ? (
            <div className="flex flex-wrap gap-1 rounded-xl bg-neutral-100 p-1" role="group" aria-label="Output field">
              {names.map((name) => (
                <button
                  key={name}
                  type="button"
                  aria-pressed={name === field}
                  onClick={() => setPicked(name)}
                  className={cx(
                    'rounded-lg px-2.5 py-1 font-mono text-xs transition',
                    name === field ? 'bg-neutral-950 text-white' : 'text-neutral-600 hover:bg-white',
                  )}
                >
                  {name}
                </button>
              ))}
            </div>
          ) : null}
        </div>
        {field ? (
          <>
            <div className="mt-4 h-56 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <ComposedChart data={points} margin={{ top: 8, right: 8, bottom: 0, left: 0 }}>
                  <defs>
                    <linearGradient id="cobol-fill" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="0" stopColor="#f97316" stopOpacity={0.35} />
                      <stop offset="1" stopColor="#f97316" stopOpacity={0.02} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid vertical={false} stroke="#e5e5e5" />
                  <XAxis dataKey="record" tickLine={false} axisLine={false} minTickGap={24} tick={{ fill: '#737373', fontSize: 12 }} />
                  <YAxis
                    width={56}
                    tickLine={false}
                    axisLine={false}
                    tick={{ fill: '#737373', fontSize: 12 }}
                    tickFormatter={(v) => Number(v).toLocaleString('en-IN', { notation: 'compact' })}
                  />
                  <Tooltip
                    labelFormatter={(record) => `Record ${record}`}
                    contentStyle={{ borderRadius: 12, border: 'none', background: '#171717', color: '#fff', fontSize: 12 }}
                    itemStyle={{ color: '#fff' }}
                  />
                  <Area dataKey="cobol" name="COBOL" type="monotone" stroke="#f97316" strokeWidth={2} fill="url(#cobol-fill)" />
                  <Line dataKey="python" name="Python" type="monotone" stroke="#171717" strokeWidth={1.5} strokeDasharray="4 4" dot={false} />
                </ComposedChart>
              </ResponsiveContainer>
            </div>
            <p className="mt-3 flex flex-wrap gap-x-5 gap-y-1 text-xs text-neutral-600">
              <span className="flex items-center gap-2">
                <span className="h-0.5 w-5 bg-orange-500" aria-hidden="true" />
                COBOL
              </span>
              <span className="flex items-center gap-2">
                <span className="w-5 border-t-2 border-dashed border-neutral-900" aria-hidden="true" />
                Python, final attempt
              </span>
            </p>
          </>
        ) : (
          <p className="mt-6 text-sm text-neutral-500">
            {outputs.isPending
              ? 'Loading the outputs...'
              : outputs.isError
                ? 'The outputs of this run could not be loaded.'
                : 'This program prints no decimal amounts to plot.'}
          </p>
        )}
      </section>
    </Card>
  )
}

function ResultDonut({ job }: { job: Job }) {
  const uploaded = job.parity
  if (!uploaded) return null
  const generated = job.generated_parity
  const matched = uploaded.matched + (generated?.matched ?? 0)
  const total = uploaded.records + (generated?.records ?? 0)
  const parts = [
    { name: 'Your records, matched', value: uploaded.matched, color: '#f97316' },
    { name: 'Generated tests, matched', value: generated?.matched ?? 0, color: '#171717' },
    { name: 'Different', value: total - matched, color: '#e11d48' },
  ]
  return (
    <Card className="min-w-0 p-6">
      <section aria-label="Results by test input">
        <h2 className="font-semibold">Results by test input</h2>
        <div className="mt-4 flex flex-wrap items-center justify-center gap-6 xl:flex-col">
          <div className="relative h-40 w-40">
            <PieChart width={160} height={160}>
              <Pie
                data={parts.filter((part) => part.value > 0)}
                dataKey="value"
                nameKey="name"
                innerRadius={54}
                outerRadius={78}
                startAngle={90}
                endAngle={-270}
                stroke="#fff"
                strokeWidth={2}
                isAnimationActive={false}
              >
                {parts
                  .filter((part) => part.value > 0)
                  .map((part) => (
                    <Cell key={part.name} fill={part.color} />
                  ))}
              </Pie>
            </PieChart>
            <div className="pointer-events-none absolute inset-0 grid place-content-center text-center">
              <span className="text-2xl font-bold tabular-nums">{matched}</span>
              <span className="text-xs text-neutral-500">of {total} match</span>
            </div>
          </div>
          <ul className="w-full max-w-xs space-y-2 text-sm">
            {parts.map((part) => (
              <li key={part.name} className="flex items-center gap-2">
                <span className="h-2.5 w-2.5 rounded-full" style={{ background: part.color }} aria-hidden="true" />
                <span className="flex-1 text-neutral-600">{part.name}</span>
                <span className="font-semibold tabular-nums">{part.value}</span>
              </li>
            ))}
          </ul>
        </div>
      </section>
    </Card>
  )
}
