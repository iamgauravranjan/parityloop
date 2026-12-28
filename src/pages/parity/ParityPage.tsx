import { useParams } from 'react-router-dom'
import type { components } from '../../api/types'
import type { Job, Parity } from '../../api/schemas'
import { EmptyState } from '../../components/EmptyState'
import { Icon } from '../../components/icons'
import JobGate from '../../components/JobGate'
import { Card, PageHeader, Pill } from '../../components/ui'
import OutputsPanel from './OutputsPanel'
import { cx } from '../../components/styles'

export default function ParityPage() {
  const { jobId } = useParams()
  return (
    <JobGate jobId={jobId}>
      {(job) =>
        job.parity ? (
          <ParityReport job={job} parity={job.parity} />
        ) : (
          <EmptyState title="No parity report" hint="This run has no comparison results." />
        )
      }
    </JobGate>
  )
}

function Gauge({ percent, good }: { percent: number; good: boolean }) {
  const radius = 54
  const circumference = 2 * Math.PI * radius
  const offset = circumference * (1 - percent / 100)
  return (
    <svg viewBox="0 0 128 128" className="h-36 w-36 -rotate-90" aria-hidden="true">
      <circle cx="64" cy="64" r={radius} fill="none" stroke="#e5e5e5" strokeWidth="12" />
      <circle
        cx="64"
        cy="64"
        r={radius}
        fill="none"
        stroke={good ? '#10b981' : '#f43f5e'}
        strokeWidth="12"
        strokeLinecap="round"
        strokeDasharray={circumference}
        strokeDashoffset={offset}
        className="transition-[stroke-dashoffset] duration-700"
      />
    </svg>
  )
}

function ParityReport({ job, parity }: { job: Job; parity: Parity }) {
  const allMatched = parity.matched === parity.records
  const ratio = parity.records === 0 ? 0 : (parity.matched / parity.records) * 100
  const percentage = ratio.toFixed(1)
  const shrunk = parity.failures.filter((f) => f.shrunk).length
  const fields = new Set(parity.failures.map((f) => f.field))

  return (
    <div className="space-y-8">
      <PageHeader
        eyebrow={`Run ${job.job_id}`}
        title="Parity report"
        subtitle="GnuCOBOL and the Python port ran on the same input records. Every output field was compared as an exact decimal string: no floats, no tolerance."
      />

      <Card className="grid items-center gap-8 p-8 lg:grid-cols-[auto_minmax(0,1fr)]">
        <div className="relative mx-auto">
          <Gauge percent={ratio} good={allMatched} />
          <div className="absolute inset-0 grid place-items-center text-center">
            <div>
              <div className="text-2xl font-extrabold tabular-nums tracking-tight">{percentage}%</div>
              <div className="text-xs font-medium text-neutral-500">parity</div>
            </div>
          </div>
        </div>
        <div className="space-y-4">
          <p className="text-2xl font-bold tracking-tight">
            {parity.matched} of {parity.records} records matched
          </p>
          <div
            role="status"
            className={cx(
              'inline-flex items-center gap-2 rounded-xl px-4 py-2 font-semibold',
              allMatched ? 'bg-emerald-50 text-emerald-800' : 'bg-rose-50 text-rose-800',
            )}
          >
            <Icon name={allMatched ? 'shield' : 'alert'} className="h-5 w-5" />
            {allMatched ? 'All records matched.' : 'Mismatches found.'}
          </div>
          <div className="flex flex-wrap gap-2">
            <Pill>{parity.records} test inputs</Pill>
            <Pill tone={allMatched ? 'emerald' : 'rose'}>{parity.failures.length} mismatching values</Pill>
            {fields.size > 0 ? <Pill tone="amber">Fields: {[...fields].join(', ')}</Pill> : null}
            {shrunk > 0 ? <Pill tone="orange">{shrunk} shrunk to a minimal case</Pill> : null}
          </div>
        </div>
      </Card>

      {parity.failures.length === 0 ? (
        <Card className="flex items-center gap-3 p-6 text-neutral-700">
          <span className="grid h-9 w-9 place-items-center rounded-xl bg-emerald-50 text-emerald-600">
            <Icon name="check" className="h-5 w-5" />
          </span>
          No mismatches found
        </Card>
      ) : (
        <section aria-label="Mismatches" className="space-y-3">
          <div className="flex flex-wrap items-end justify-between gap-2">
            <h2 className="text-lg font-semibold">Mismatches</h2>
            <p className="text-xs text-neutral-500">
              Shrunk rows are the simplest inputs found that still make COBOL and Python disagree.
            </p>
          </div>
          <Card className="overflow-x-auto">
            <table className="w-full border-collapse text-left text-sm">
              <thead className="bg-neutral-50 text-xs uppercase tracking-wide text-neutral-500">
                <tr>
                  <th className="px-5 py-3 font-semibold">Record</th>
                  <th className="px-5 py-3 font-semibold">Field</th>
                  <th className="px-5 py-3 font-semibold">COBOL (expected)</th>
                  <th className="px-5 py-3 font-semibold">Python (got)</th>
                  <th className="px-5 py-3 font-semibold">Shrunk</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-neutral-100">
                {parity.failures.map((failure: components['schemas']['Failure']) => (
                  <tr
                    key={`${failure.record}-${failure.field}`}
                    className={failure.shrunk ? 'bg-orange-50/50' : 'bg-white'}
                  >
                    <td className="px-5 py-3 font-mono text-neutral-600">#{failure.record}</td>
                    <td className="px-5 py-3 font-semibold">{failure.field}</td>
                    <td className="px-5 py-3">
                      <code className="rounded-md bg-emerald-50 px-2 py-0.5 font-mono text-emerald-800">
                        {failure.expected}
                      </code>
                    </td>
                    <td className="px-5 py-3">
                      <code className="rounded-md bg-rose-50 px-2 py-0.5 font-mono text-rose-800">{failure.got}</code>
                    </td>
                    <td className="px-5 py-3">
                      {failure.shrunk ? (
                        <Pill tone="orange">
                          <Icon name="shrink" className="h-3 w-3" />
                          Shrunk
                        </Pill>
                      ) : (
                        <span className="text-neutral-400">No</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Card>
        </section>
      )}

      <OutputsPanel jobId={job.job_id} javaStatus={job.java?.status} />
    </div>
  )
}
