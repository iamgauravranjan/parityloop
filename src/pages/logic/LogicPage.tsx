import { useState } from 'react'
import { useParams } from 'react-router-dom'
import { useLogic } from '../../api/hooks'
import type { BoundaryCheck, BranchCheck, Job, LogicReport, RuleCheck } from '../../api/schemas'
import CodePanel from '../../components/CodePanel'
import { EmptyState } from '../../components/EmptyState'
import { ErrorState } from '../../components/ErrorState'
import JobGate from '../../components/JobGate'
import { LoadingState } from '../../components/LoadingState'
import { cx } from '../../components/styles'
import { Card, PageHeader, Pill, StatTile } from '../../components/ui'
import { OutputsTable } from '../parity/OutputsPanel'

export default function LogicPage() {
  const { jobId } = useParams()
  return <JobGate jobId={jobId}>{(job) => <LogicMatch job={job} />}</JobGate>
}

function LogicMatch({ job }: { job: Job }) {
  const logic = useLogic(job.job_id, job.java?.status)
  return (
    <div className="space-y-8">
      <PageHeader
        eyebrow={`Run ${job.job_id}`}
        title="Logic match"
        subtitle="Does the port follow the same logic, not just give the same totals? Each rule is checked on the records that ran its COBOL lines. Extra inputs are generated from the COBOL's own conditions."
      />
      {logic.isPending ? (
        <LoadingState label="Loading the logic report..." />
      ) : logic.isError ? (
        logic.error.code === 'NOT_FOUND' ? (
          <EmptyState title="No logic report" hint={logic.error.message} />
        ) : (
          <ErrorState error={logic.error} onRetry={logic.error.retryable ? () => void logic.refetch() : undefined} />
        )
      ) : (
        <Report job={job} report={logic.data} />
      )}
    </div>
  )
}

function Report({ job, report }: { job: Job; report: LogicReport }) {
  // Such a rule has no output of its own to compare, whether or not records ran it.
  const unlinked = report.rules.filter((rule) => rule.status === 'not_tested' && rule.fields.length === 0).length
  const tested = report.rules.filter((rule) => rule.status !== 'not_tested')
  const untested = report.rules.length - tested.length - unlinked
  const passed = tested.filter((rule) => rule.status === 'passed').length
  const found = report.boundaries.filter((b) => b.status !== 'not_found').length
  const generated = report.generated
  return (
    <>
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatTile
          icon="check"
          label="Rules passed"
          value={`${passed} of ${report.rules.length}`}
          hint={
            [
              unlinked ? `${unlinked} not linked to an output` : null,
              untested ? `${untested} not tested by any record` : null,
            ].filter(Boolean).join(', ') || 'every rule was tested'
          }
          tone={passed < tested.length ? 'bad' : passed === report.rules.length ? 'good' : 'warn'}
        />
        <StatTile
          icon="layers"
          label="Branches exercised"
          value={`${report.branches_covered} of ${report.branches_total}`}
          hint="IF and EVALUATE paths the COBOL really took"
          tone={report.branches_covered === report.branches_total ? 'good' : 'warn'}
        />
        <StatTile
          icon="scale"
          label="Boundaries tested"
          value={`${found} of ${report.boundaries.length}`}
          hint="closest inputs found on both sides of a limit"
          tone={found === report.boundaries.length ? 'good' : 'warn'}
        />
        <StatTile
          icon="spark"
          label="Generated tests matched"
          value={generated ? `${generated.matched} of ${generated.records}` : 'none'}
          hint="Python, on inputs you did not upload"
          tone={generated && generated.matched < generated.records ? 'bad' : 'default'}
        />
      </div>

      {report.note ? (
        <p className="rounded-2xl border border-amber-200 bg-amber-50 px-5 py-3 text-sm text-amber-900">{report.note}</p>
      ) : null}

      <RuleMap job={job} rules={report.rules} />
      <Branches branches={report.branches} />
      <Boundaries boundaries={report.boundaries} />

      {generated ? (
        <section aria-label="Generated tests" className="space-y-3">
          <Heading title="Generated tests" hint="What each program printed for the inputs made from the COBOL. A mismatch here goes back into the repair loop." />
          <OutputsTable outputs={generated} />
        </section>
      ) : null}
    </>
  )
}

function Heading({ title, hint }: { title: string; hint: string }) {
  return (
    <div>
      <h2 className="text-lg font-semibold">{title}</h2>
      <p className="mt-1 text-sm text-neutral-500">{hint}</p>
    </div>
  )
}

function ruleResult(rule: RuleCheck) {
  if (rule.status === 'not_tested') return <Pill>{rule.fields.length ? 'not tested' : 'not linked to an output'}</Pill>
  if (rule.status === 'failed') return <Pill tone="rose">{`differs on ${rule.failed_records} of ${rule.records} records`}</Pill>
  return <Pill tone="emerald">{`passed on ${rule.records} records`}</Pill>
}

function RuleMap({ job, rules }: { job: Job; rules: RuleCheck[] }) {
  const [selectedId, setSelectedId] = useState(rules[0]?.id)
  const selected = rules.find((rule) => rule.id === selectedId)
  const text = new Map((job.rules ?? []).map((rule) => [rule.id, rule.text]))
  if (rules.length === 0) return null
  return (
    <section aria-label="Rule map" className="space-y-3">
      <Heading
        title="Rule by rule"
        hint="Select a rule to highlight it in both programs. Python lines are suggested by shared constants and names, so confirm them in review."
      />
      <div className="grid gap-2.5 lg:grid-cols-2">
        {rules.map((rule) => (
          <button
            key={rule.id}
            type="button"
            data-testid={`logic-rule-${rule.id}`}
            aria-pressed={rule.id === selectedId}
            onClick={() => setSelectedId(rule.id)}
            className={cx(
              'rounded-2xl border p-4 text-left transition',
              rule.id === selectedId ? 'border-orange-500 bg-orange-50 ring-1 ring-orange-500' : 'border-neutral-200 bg-white hover:border-orange-300',
            )}
          >
            <span className="flex flex-wrap items-center gap-2">
              <span className="rounded-lg bg-neutral-900 px-1.5 py-0.5 font-mono text-xs font-semibold text-white">{rule.id}</span>
              {ruleResult(rule)}
            </span>
            <span className="mt-2 block break-words text-sm text-neutral-900">{text.get(rule.id)}</span>
            <span className="mt-2 block font-mono text-xs text-neutral-500">
              COBOL {rule.cobol_lines.join(', ')} → {rule.python_lines.length > 0 ? `Python ${rule.python_function ?? ''}() ${rule.python_lines.join(', ')}` : 'no Python line suggested'}
            </span>
            {rule.fields.length > 0 ? (
              <span className="mt-1 block text-xs text-neutral-500">Changes: {rule.fields.join(', ')}</span>
            ) : (
              <span className="mt-1 block text-xs text-neutral-500">
                These lines set no output themselves, so they cannot be scored alone. See Branch coverage for the paths that ran.
              </span>
            )}
          </button>
        ))}
      </div>
      <div className="grid gap-6 xl:grid-cols-2">
        <Card className="overflow-hidden">
          <h3 className="border-b border-neutral-200 px-5 py-3 font-semibold">COBOL</h3>
          <CodePanel language="cobol" code={job.cobol_source ?? ''} highlightLines={selected?.cobol_lines ?? []} height="320px" />
        </Card>
        <Card className="overflow-hidden">
          <h3 className="border-b border-neutral-200 px-5 py-3 font-semibold">Python</h3>
          <CodePanel language="python" code={job.python_code ?? ''} highlightLines={selected?.python_lines ?? []} height="320px" />
        </Card>
      </div>
    </section>
  )
}

const cell = 'px-5 py-3'

function Branches({ branches }: { branches: BranchCheck[] }) {
  if (branches.length === 0) return null
  return (
    <section aria-label="Branch coverage" className="space-y-3">
      <Heading title="Branch coverage" hint="Measured with GnuCOBOL's statement trace. A branch no input could reach is listed, not hidden." />
      <Card className="overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead className="bg-neutral-50 text-xs uppercase tracking-wide text-neutral-500">
            <tr>
              {['Line', 'Condition', 'Branch', 'Your records', 'Generated', 'Result'].map((name) => (
                <th key={name} className={cx(cell, 'font-semibold')}>{name}</th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-neutral-100">
            {branches.map((branch, index) => (
              <tr key={index} data-testid="branch-row" className={branch.covered ? undefined : 'bg-amber-50/60'}>
                <td className={cx(cell, 'font-mono text-neutral-500')}>{branch.line}</td>
                <td className={cx(cell, 'font-mono text-xs')}>{branch.condition}</td>
                <td className={cx(cell, 'font-mono text-xs')}>{branch.label}</td>
                <td className={cx(cell, 'tabular-nums')}>{branch.uploaded_records}</td>
                <td className={cx(cell, 'tabular-nums')}>{branch.generated_records}</td>
                <td className={cell}>
                  {branch.covered ? (
                    <Pill tone="emerald">exercised</Pill>
                  ) : (
                    <Pill tone="amber">{branch.measurable ? 'not reached' : 'cannot be measured'}</Pill>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </Card>
    </section>
  )
}

const boundaryResult = {
  passed: <Pill tone="emerald">both sides match</Pill>,
  failed: <Pill tone="rose">differs</Pill>,
  not_found: <Pill tone="amber">no input found</Pill>,
}

function Boundaries({ boundaries }: { boundaries: BoundaryCheck[] }) {
  if (boundaries.length === 0) return null
  return (
    <section aria-label="Boundary tests" className="space-y-3">
      <Heading title="Boundary tests" hint="For each numeric limit: two nearly identical inputs that make the COBOL go different ways." />
      <Card className="overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead className="bg-neutral-50 text-xs uppercase tracking-wide text-neutral-500">
            <tr>
              {['Line', 'Limit', 'Inputs on either side', 'Result'].map((name) => (
                <th key={name} className={cx(cell, 'font-semibold')}>{name}</th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-neutral-100">
            {boundaries.map((boundary, index) => (
              <tr key={index} data-testid="boundary-row" className="align-top">
                <td className={cx(cell, 'font-mono text-neutral-500')}>{boundary.line}</td>
                <td className={cx(cell, 'font-mono text-xs')}>{boundary.condition}</td>
                <td className={cx(cell, 'whitespace-pre font-mono text-xs')}>{boundary.inputs.join('\n') || '-'}</td>
                <td className={cell}>{boundaryResult[boundary.status]}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </Card>
    </section>
  )
}
