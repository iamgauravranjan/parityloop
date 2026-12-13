import { Bar, BarChart, CartesianGrid, Cell, LabelList, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { useLatestEvaluation } from '../../api/hooks'
import type { EvalRow } from '../../api/schemas'
import { EmptyState } from '../../components/EmptyState'
import { ErrorState } from '../../components/ErrorState'
import { Icon } from '../../components/icons'
import { LoadingState } from '../../components/LoadingState'
import { Card, PageHeader, Pill } from '../../components/ui'
import { cx } from '../../components/styles'

function isLoop(run: EvalRow) {
  return /parityloop/i.test(run.name)
}

export default function ComparePage() {
  const latest = useLatestEvaluation()

  if (latest.isPending) return <LoadingState label="Loading the comparison..." />
  if (latest.isError) return <ErrorState error={latest.error} onRetry={() => void latest.refetch()} />

  const evaluation = latest.data

  const header = (
    <PageHeader
      eyebrow="Evaluation"
      title="One-shot vs ParityLoop"
      subtitle="The same sample programs, ported two ways: a single Gemini prompt with no checking, and the full ParityLoop (COBOL decimal runtime, exact comparison, shrink and repair). Parity is the share of test inputs whose every output field matched GnuCOBOL."
    />
  )

  if (evaluation.runs.length === 0) {
    return (
      <div>
        {header}
        <EmptyState title="No runs to compare." hint="Run the evaluation to fill this page." />
      </div>
    )
  }

  const chartData = evaluation.runs.map((run) => ({
    name: run.name,
    parity: Number(run.parity_percent),
    loop: isLoop(run),
  }))

  return (
    <div className="space-y-8">
      {header}

      <div className="grid gap-4 md:grid-cols-2">
        {evaluation.runs.map((run) => {
          const loop = isLoop(run)
          return (
            <div
              key={run.name}
              className={cx(
                'relative overflow-hidden rounded-2xl p-6 shadow-sm',
                loop
                  ? 'bg-gradient-to-br from-indigo-600 to-violet-700 text-white shadow-indigo-600/30'
                  : 'border border-slate-200 bg-white',
              )}
            >
              {loop ? (
                <div className="absolute -right-8 -top-8 h-36 w-36 rounded-full bg-white/10 blur-2xl" aria-hidden="true" />
              ) : null}
              <div className="relative">
                <div className="flex items-center justify-between gap-3">
                  <span className={cx('font-semibold', loop ? 'text-indigo-100' : 'text-slate-600')}>{run.name}</span>
                  {loop ? (
                    <span className="inline-flex items-center gap-1 rounded-full bg-white/15 px-2.5 py-0.5 text-xs font-semibold">
                      <Icon name="shield" className="h-3.5 w-3.5" />
                      Verified loop
                    </span>
                  ) : (
                    <Pill>Baseline</Pill>
                  )}
                </div>
                <div className="mt-4 text-5xl font-extrabold tabular-nums tracking-tight">{run.parity_percent}%</div>
                <div className={cx('mt-1 text-sm', loop ? 'text-indigo-100' : 'text-slate-500')}>parity on test inputs</div>
                <dl className={cx('mt-6 grid grid-cols-4 gap-3 border-t pt-4 text-sm', loop ? 'border-white/20' : 'border-slate-100')}>
                  {[
                    ['Failing', String(run.failing_cases)],
                    ['Seconds', String(run.seconds)],
                    ['Tokens', run.tokens.toLocaleString()],
                    ['Cost', `$${run.cost_usd}`],
                  ].map(([label, value]) => (
                    <div key={label}>
                      <dt className={cx('text-xs', loop ? 'text-indigo-200' : 'text-slate-400')}>{label}</dt>
                      <dd className="mt-0.5 font-semibold tabular-nums">{value}</dd>
                    </div>
                  ))}
                </dl>
              </div>
            </div>
          )
        })}
      </div>

      <div className="grid gap-6 lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
        <Card className="p-6">
          <h2 className="text-lg font-semibold">Parity by run</h2>
          <div className="mt-4 h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartData} margin={{ top: 24, right: 16, bottom: 8, left: 0 }} barCategoryGap="30%">
                <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#e2e8f0" />
                <XAxis dataKey="name" tickLine={false} axisLine={false} tick={{ fill: '#475569', fontSize: 12 }} />
                <YAxis
                  domain={[0, 100]}
                  tickLine={false}
                  axisLine={false}
                  tick={{ fill: '#94a3b8', fontSize: 12 }}
                  tickFormatter={(v) => `${v}%`}
                />
                <Tooltip
                  cursor={{ fill: 'rgba(99,102,241,0.06)' }}
                  formatter={(value) => [`${value}%`, 'Parity']}
                  contentStyle={{ borderRadius: 12, border: '1px solid #e2e8f0' }}
                />
                <Bar dataKey="parity" name="Parity %" radius={[8, 8, 0, 0]}>
                  {chartData.map((entry) => (
                    <Cell key={entry.name} fill={entry.loop ? '#6366f1' : '#cbd5e1'} />
                  ))}
                  <LabelList
                    dataKey="parity"
                    position="top"
                    formatter={(v) => `${Number(v).toFixed(1)}%`}
                    style={{ fill: '#334155', fontSize: 12, fontWeight: 600 }}
                  />
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card className="p-6">
          <h2 className="text-lg font-semibold">Why the loop wins</h2>
          <ul className="mt-4 space-y-4 text-sm text-slate-600">
            {[
              ['scale', 'Exact decimals', 'COBOL truncation, ROUNDED and PIC sizes are reproduced by a tested runtime, not guessed with floats.'],
              ['shrink', 'Shrunk failures', 'Mismatches are reduced to the simplest failing inputs before Gemini sees them.'],
              ['repair', 'Repair until parity', 'Each attempt is re-run on every record; it stops only when all outputs match or attempts run out.'],
              ['user', 'Human in the loop', 'Rules that change money are flagged for a reviewer, and edits are re-verified.'],
            ].map(([icon, title, text]) => (
              <li key={title} className="flex gap-3">
                <span className="grid h-8 w-8 shrink-0 place-items-center rounded-lg bg-indigo-50 text-indigo-600">
                  <Icon name={icon as 'scale'} className="h-4 w-4" />
                </span>
                <span>
                  <span className="block font-semibold text-slate-900">{title}</span>
                  {text}
                </span>
              </li>
            ))}
          </ul>
        </Card>
      </div>

      <section className="space-y-3">
        <h2 className="text-lg font-semibold">Details</h2>
        <Card className="overflow-x-auto">
          <table className="w-full border-collapse text-left text-sm">
            <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
              <tr>
                <th className="px-5 py-3 font-semibold">Name</th>
                <th className="px-5 py-3 font-semibold">Parity %</th>
                <th className="px-5 py-3 font-semibold">Failing cases</th>
                <th className="px-5 py-3 font-semibold">Time (seconds)</th>
                <th className="px-5 py-3 font-semibold">Tokens</th>
                <th className="px-5 py-3 font-semibold">Cost (USD)</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {evaluation.runs.map((run) => (
                <tr key={run.name} className={isLoop(run) ? 'bg-indigo-50/40' : undefined}>
                  <td className="px-5 py-3 font-semibold">{run.name}</td>
                  <td className="px-5 py-3 tabular-nums">{run.parity_percent}%</td>
                  <td className="px-5 py-3 tabular-nums">{run.failing_cases}</td>
                  <td className="px-5 py-3 tabular-nums">{run.seconds}</td>
                  <td className="px-5 py-3 tabular-nums">{run.tokens}</td>
                  <td className="px-5 py-3 tabular-nums">${run.cost_usd}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      </section>
    </div>
  )
}
