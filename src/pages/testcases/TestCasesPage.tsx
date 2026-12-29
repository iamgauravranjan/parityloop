import { useState } from 'react'
import { useParams } from 'react-router-dom'
import { useRunTestCases, useTestCases } from '../../api/hooks'
import type { OwnCase, TestCaseList, TestReport } from '../../api/schemas'
import { ErrorState } from '../../components/ErrorState'
import { Icon } from '../../components/icons'
import JobGate from '../../components/JobGate'
import { LoadingState } from '../../components/LoadingState'
import PickRun from '../../components/PickRun'
import StartedPrograms from '../../components/StartedPrograms'
import { buttonClasses, cx } from '../../components/styles'
import { Card, PageHeader, Pill } from '../../components/ui'
import { OutputLine } from '../parity/OutputsPanel'

type Program = TestReport['programs'][number]['program']

const programs: Program[] = ['cobol', 'python', 'java']
const names: Record<Program, string> = { cobol: 'COBOL', python: 'Python', java: 'Java' }

export default function TestCasesPage() {
  const { jobId } = useParams()
  return (
    <>
      <PageHeader
        eyebrow={jobId ? `Run ${jobId}` : undefined}
        title="Test cases"
        subtitle="Each case has a known answer, worked out from the bank rules and not copied from a program. COBOL, Python and Java all have to give it."
      />
      {jobId ? (
        <JobGate key={jobId} jobId={jobId}>{() => <Cases jobId={jobId} />}</JobGate>
      ) : (
        <PickRun page="tests" question="Which run do you want to test?" />
      )}
    </>
  )
}

function Cases({ jobId }: { jobId: string }) {
  const list = useTestCases(jobId)
  if (list.isPending) return <LoadingState label="Loading the test cases..." />
  if (list.isError) return <ErrorState error={list.error} onRetry={() => void list.refetch()} />
  return <Judge jobId={jobId} list={list.data} />
}

function Judge({ jobId, list }: { jobId: string; list: TestCaseList }) {
  const run = useRunTestCases()
  const [record, setRecord] = useState('')
  const [answers, setAnswers] = useState<Record<string, string>>({})

  const filled = Object.fromEntries(Object.entries(answers).filter(([, value]) => value.trim()))
  const hasAnswer = Object.keys(filled).length > 0
  const wrongWidth = Boolean(record && list.sample_record && record.length !== list.sample_record.length)
  const own: OwnCase | undefined = record ? { input: record, expected: filled } : undefined
  const count = list.cases.length + (own ? 1 : 0)
  const report = run.data
  const rows: TestReport['results'] = report?.results ?? list.cases.map((item) => ({ case: item, outputs: {} }))

  return (
    <div className="space-y-6">
      <Card className="p-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="font-semibold">Add your own test case (optional)</h2>
          {list.sample_record ? (
            <button
              type="button"
              className="text-sm font-medium text-orange-700 underline underline-offset-2"
              onClick={() => setRecord(list.sample_record ?? '')}
            >
              Start from record 1
            </button>
          ) : null}
        </div>
        <p className="mt-1 text-sm text-neutral-600">
          Type a record, work out the answer on a calculator, and enter it. Boxes you leave empty are not checked.
        </p>
        <label htmlFor="own-case" className="mt-4 block text-xs font-medium text-neutral-500">Input record</label>
        <input
          id="own-case"
          value={record}
          onChange={(event) => setRecord(event.target.value)}
          placeholder={list.sample_record ?? undefined}
          spellCheck={false}
          autoComplete="off"
          aria-invalid={wrongWidth}
          aria-describedby="own-case-hint"
          className="mt-1 w-full rounded-xl border border-neutral-300 px-3 py-2.5 font-mono text-sm"
        />
        <p id="own-case-hint" className={cx('mt-1 text-xs', wrongWidth ? 'text-rose-700' : 'text-neutral-500')}>
          {`${record.length} of ${list.sample_record?.length ?? 0} characters`}
        </p>
        {record ? (
          <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {list.fields.map((field) => (
              <label key={field} className="block text-xs font-medium text-neutral-500">
                {`Expected ${field}`}
                <input
                  value={answers[field] ?? ''}
                  onChange={(event) => setAnswers({ ...answers, [field]: event.target.value })}
                  autoComplete="off"
                  className="mt-1 w-full rounded-xl border border-neutral-300 px-3 py-2 font-mono text-sm text-neutral-900"
                />
              </label>
            ))}
          </div>
        ) : null}
        {record && !hasAnswer ? <p className="mt-3 text-sm text-amber-800">Enter at least one expected answer.</p> : null}
      </Card>

      {list.cases.length ? null : (
        <p className="rounded-2xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">
          Prepared test cases exist for the sample programs only. For this program, add your own case above.
        </p>
      )}

      <button
        type="button"
        disabled={!count || run.isPending || wrongWidth || Boolean(own && !hasAnswer)}
        onClick={() => run.mutate({ jobId, own })}
        className={cx(buttonClasses.primary, 'px-6 py-3 text-base')}
      >
        <Icon name="check" className="h-5 w-5" />
        {count === 1 ? 'Run 1 test case' : `Run all ${count} test cases`}
      </button>

      <div aria-live="polite">
        {run.isPending ? (
          <LoadingState label="Compiling and running COBOL, Python and Java..." />
        ) : run.isError ? (
          <ErrorState error={run.error} hint={run.error.code === 'INVALID_INPUT' ? null : undefined} />
        ) : report ? (
          <Score report={report} />
        ) : null}
      </div>

      {run.isPending || !rows.length ? null : (
        <Card className="overflow-hidden">
          <h2 className="px-5 py-4 font-semibold">{report ? 'Case by case' : 'The test cases'}</h2>
          <ol className="divide-y divide-neutral-200 border-t border-neutral-200">
            {rows.map((row, index) => (
              <CaseRow key={index} number={index + 1} row={row} />
            ))}
          </ol>
        </Card>
      )}

      {report && !run.isPending ? (
        <Card className="overflow-hidden">
          <div className="px-5 py-4">
            <h2 className="font-semibold">What just ran</h2>
            <p className="mt-1 text-sm text-neutral-600">
              Each row is a real program started on the server. Run again and the process IDs and times change.
            </p>
          </div>
          <StartedPrograms steps={report.steps} />
        </Card>
      ) : null}
    </div>
  )
}

function Score({ report }: { report: TestReport }) {
  const passed = report.programs.every((item) => item.passed === item.total)
  const total = report.results.length
  const missing = programs.filter((name) => !report.programs.some((item) => item.program === name))
  return (
    <section
      aria-label="Test result"
      className={cx('rounded-2xl border p-5', passed ? 'border-emerald-200 bg-emerald-50' : 'border-rose-200 bg-rose-50')}
    >
      <h2 className={cx('text-lg font-semibold', passed ? 'text-emerald-900' : 'text-rose-900')}>
        {passed
          ? `Passed: ${report.programs.map((item) => names[item.program]).join(', ')} gave the right answer on ${total === 1 ? 'the test case' : `all ${total} test cases`}`
          : 'Some test cases failed'}
      </h2>
      <ul className="mt-4 grid gap-3 sm:grid-cols-3">
        {report.programs.map((item) => {
          const good = item.passed === item.total
          return (
            <li key={item.program} data-testid={`score-${item.program}`} className="rounded-xl bg-white p-4 ring-1 ring-neutral-200">
              <p className="flex items-center gap-2 text-sm font-medium text-neutral-600">
                <Icon name={good ? 'check' : 'x'} className={cx('h-4 w-4', good ? 'text-emerald-600' : 'text-rose-600')} strokeWidth={3} />
                {names[item.program]}
              </p>
              <p className="mt-1 text-2xl font-bold tabular-nums">{`${item.passed} / ${item.total}`}</p>
              <p className="text-xs break-words text-neutral-500">{item.error ? `Could not run: ${item.error}` : 'test cases passed'}</p>
            </li>
          )
        })}
      </ul>
      {missing.length ? (
        <p className="mt-3 text-sm text-neutral-700">{`Not tested: this run has no ${missing.map((name) => names[name]).join(' or ')} code.`}</p>
      ) : null}
    </section>
  )
}

function CaseRow({ number, row }: { number: number; row: TestReport['results'][number] }) {
  const ran = programs.filter((name) => row.outputs[name])
  const passed = ran.every((name) => row.outputs[name]?.passed)
  const wrong = [...new Set(ran.flatMap((name) => row.outputs[name]?.wrong_fields ?? []))]
  const expected = Object.entries(row.case.expected).map(([field, value]) => `${field}=${value}`).join(';')
  return (
    <li data-testid="test-case" className={cx('px-5 py-4', row.case.own && 'bg-orange-50')}>
      <div className="flex flex-wrap items-center gap-2 text-sm">
        <span className="font-semibold">{`${number}. ${row.case.name}`}</span>
        {ran.length ? <Pill tone={passed ? 'emerald' : 'rose'}>{passed ? 'passed' : 'failed'}</Pill> : null}
      </div>
      {row.case.why ? <p className="mt-1 text-sm text-neutral-600">{row.case.why}</p> : null}
      <dl className="mt-2 grid grid-cols-[4.5rem_minmax(0,1fr)] gap-x-3 gap-y-1 font-mono text-xs leading-5 break-all">
        <dt className="font-sans text-neutral-500">Input</dt>
        <dd>{row.case.input}</dd>
        <dt className="font-sans text-neutral-500">Expected</dt>
        <dd><OutputLine line={expected} diffFields={wrong} side="cobol" /></dd>
        {ran.map((name) => (
          <div key={name} className="contents">
            <dt className="flex items-center gap-1 self-start font-sans text-neutral-500">
              {names[name]}
              <span role="img" aria-label={row.outputs[name]?.passed ? 'right answer' : 'wrong answer'}>
                <Icon
                  name={row.outputs[name]?.passed ? 'check' : 'x'}
                  className={cx('h-3 w-3', row.outputs[name]?.passed ? 'text-emerald-600' : 'text-rose-600')}
                  strokeWidth={3}
                />
              </span>
            </dt>
            <dd><OutputLine line={row.outputs[name]?.output ?? null} diffFields={row.outputs[name]?.wrong_fields ?? []} side="port" /></dd>
          </div>
        ))}
      </dl>
    </li>
  )
}
