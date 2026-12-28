import { useState } from 'react'
import { useParams } from 'react-router-dom'
import { useLogic } from '../../api/hooks'
import type { Job, TrapCheck } from '../../api/schemas'
import CodePanel from '../../components/CodePanel'
import { EmptyState } from '../../components/EmptyState'
import { ErrorState } from '../../components/ErrorState'
import { Icon } from '../../components/icons'
import JobGate from '../../components/JobGate'
import { LoadingState } from '../../components/LoadingState'
import { cx } from '../../components/styles'
import { Card, PageHeader, Pill, StatTile } from '../../components/ui'

export default function TrapsPage() {
  const { jobId } = useParams()
  return <JobGate jobId={jobId}>{(job) => <TrapScanner job={job} />}</JobGate>
}

function TrapScanner({ job }: { job: Job }) {
  const logic = useLogic(job.job_id, job.java?.status)
  return (
    <div className="space-y-8">
      <PageHeader
        eyebrow={`Run ${job.job_id}`}
        title="COBOL trap scanner"
        subtitle="We know where COBOL hides money bugs, and test those spots first. For each trap we run a copy of the COBOL that ignores it. Every record where the output changes is a record that can catch the bug."
      />
      {logic.isPending ? (
        <LoadingState label="Loading the trap scan..." />
      ) : logic.isError ? (
        logic.error.code === 'NOT_FOUND' ? (
          <EmptyState title="No trap scan" hint={logic.error.message} />
        ) : (
          <ErrorState error={logic.error} onRetry={logic.error.retryable ? () => void logic.refetch() : undefined} />
        )
      ) : logic.data.traps.length === 0 ? (
        <EmptyState title="No traps found" hint="Neither the analysis nor the scanner found a line that is easy to port wrongly." />
      ) : (
        <Traps job={job} traps={logic.data.traps} />
      )}
    </div>
  )
}

const triggers = (trap: TrapCheck) => trap.uploaded_records + trap.generated_records

function Traps({ job, traps }: { job: Job; traps: TrapCheck[] }) {
  const [selected, setSelected] = useState(0)
  const live = traps.filter((trap) => triggers(trap) > 0)
  const caught = live.filter((trap) => trap.first_attempt_failed > 0).length
  const passed = live.filter((trap) => trap.status === 'passed').length
  return (
    <>
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatTile icon="alert" label="Traps found" value={traps.length} hint="by the analysis and by the scanner" />
        <StatTile
          icon="coin"
          label="Change the output"
          value={live.length}
          hint="proven with at least one test record"
          tone={live.length > 0 ? 'warn' : 'default'}
        />
        <StatTile
          icon="x"
          label="First Python fell into"
          value={`${caught} of ${live.length}`}
          hint="before any repair"
          tone={caught > 0 ? 'bad' : 'default'}
        />
        <StatTile
          icon="check"
          label="Final Python passed"
          value={`${passed} of ${live.length}`}
          hint="on every record that triggers the trap"
          tone={passed < live.length ? 'bad' : 'good'}
        />
      </div>

      <div className="grid gap-6 xl:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
        <ul className="min-w-0 space-y-4" aria-label="Traps">
          {traps.map((trap, index) => (
            <li key={`${trap.line}-${trap.type}-${index}`}>
              <TrapCard trap={trap} selected={index === selected} onSelect={() => setSelected(index)} />
            </li>
          ))}
        </ul>
        <Card className="self-start overflow-hidden xl:sticky xl:top-6">
          <div className="flex items-center justify-between border-b border-neutral-200 px-5 py-3">
            <h2 className="font-semibold">COBOL</h2>
            <span className="text-xs text-neutral-500">Line {traps[selected]?.line}</span>
          </div>
          <CodePanel
            language="cobol"
            code={job.cobol_source ?? ''}
            highlightLines={traps[selected] ? [traps[selected].line] : []}
            height="480px"
          />
        </Card>
      </div>
    </>
  )
}

const severityTone = { low: 'neutral', medium: 'amber', high: 'rose' } as const
const foundBy = { analysis: 'found by the analysis', scan: 'found by the scanner, not by the analysis', both: 'found by the analysis, measured by the scanner' }

function result(trap: TrapCheck) {
  const records = trap.measured ? triggers(trap) : trap.hit_records
  if (trap.status === 'failed') return <Pill tone="rose">{`final Python fails on ${trap.failed_records} of ${records}`}</Pill>
  if (trap.status === 'passed') return <Pill tone="emerald">{`final Python passed on ${records} of ${records}`}</Pill>
  if (trap.status === 'not_triggered') return <Pill>no test record triggers it</Pill>
  return <Pill>not tested</Pill>
}

function evidence(trap: TrapCheck): string {
  if (trap.status === 'not_tested') return 'No test record ran this line.'
  if (!trap.measured) return `Checked on the ${trap.hit_records} test records that use this line.`
  if (trap.status === 'not_triggered') {
    return `${trap.hit_records} test records ran this line, but missing the trap would not change any of their outputs.`
  }
  const yours = `Missing it changes the output on ${trap.uploaded_records} of your records`
  const made = trap.generated_records > 0 ? ` and ${trap.generated_records} generated tests` : ''
  const first =
    trap.first_attempt_failed > 0
      ? ` The first Python got ${trap.first_attempt_failed} of them wrong.`
      : ' The first Python already got them right.'
  return `${yours}${made}.${first}`
}

function TrapCard({ trap, selected, onSelect }: { trap: TrapCheck; selected: boolean; onSelect: () => void }) {
  return (
    <Card className={cx('overflow-hidden', selected && 'border-orange-500 ring-1 ring-orange-500')}>
      <article data-testid="trap-card" className="p-5">
        <div className="flex flex-wrap items-center gap-2">
          <h3 className="font-semibold">{trap.type}</h3>
          <Pill tone={severityTone[trap.severity]}>{trap.severity}</Pill>
          {result(trap)}
          <button
            type="button"
            aria-pressed={selected}
            onClick={onSelect}
            className="ml-auto text-sm font-semibold text-orange-700 hover:underline"
          >
            Show line {trap.line}
          </button>
        </div>
        <p className="mt-3 overflow-x-auto whitespace-pre rounded-lg bg-neutral-900 px-3 py-2 font-mono text-xs text-neutral-100">
          {trap.code}
        </p>
        <dl className="mt-4 grid gap-4 text-sm sm:grid-cols-2">
          <div>
            <dt className="font-semibold text-emerald-700">What COBOL does</dt>
            <dd className="mt-1 text-neutral-700">{trap.cobol_does}</dd>
          </div>
          <div>
            <dt className="font-semibold text-rose-700">What a naive port does</dt>
            <dd className="mt-1 text-neutral-700">{trap.naive_does}</dd>
          </div>
        </dl>
        <p className="mt-4 text-sm text-neutral-700">{evidence(trap)}</p>
        {trap.example ? <Example example={trap.example} /> : null}
        <p className="mt-3 flex items-center gap-1.5 text-xs text-neutral-500">
          <Icon name="search" className="h-3.5 w-3.5" />
          {foundBy[trap.found_by]}
        </p>
      </article>
    </Card>
  )
}

// Splits "A=1;B=2" into parts and marks those that differ from the other line.
function Line({ text, other, tone }: { text: string; other: string; tone: string }) {
  const others = other.split(';')
  return (
    <>
      {text.split(';').map((part, index) => (
        <span key={index}>
          {index > 0 ? ';' : ''}
          <span className={part.trimEnd() === others[index]?.trimEnd() ? undefined : cx('rounded px-0.5 font-semibold', tone)}>{part}</span>
        </span>
      ))}
    </>
  )
}

function Example({ example }: { example: NonNullable<TrapCheck['example']> }) {
  const rows = [
    { label: example.source === 'uploaded' ? `Your record ${example.record}` : `Generated test ${example.record}`, value: example.input },
    { label: 'COBOL', value: <Line text={example.cobol} other={example.missed} tone="bg-emerald-100 text-emerald-900" /> },
    { label: 'If the trap is missed', value: <Line text={example.missed} other={example.cobol} tone="bg-rose-100 text-rose-900" /> },
  ]
  return (
    <dl className="mt-3 space-y-1.5 overflow-x-auto rounded-xl border border-neutral-200 bg-neutral-50 p-3 text-xs" data-testid="trap-example">
      {rows.map((row) => (
        <div key={row.label} className="flex gap-3">
          <dt className="w-32 shrink-0 text-neutral-500">{row.label}</dt>
          <dd className="whitespace-pre font-mono text-neutral-900">{row.value}</dd>
        </div>
      ))}
    </dl>
  )
}
