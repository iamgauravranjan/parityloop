import { useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { useOutputs, useRuns, useVerify } from '../../api/hooks'
import type { Job, Verification, VerifyTarget } from '../../api/schemas'
import CodePanel from '../../components/CodePanel'
import { EmptyState } from '../../components/EmptyState'
import { ErrorState } from '../../components/ErrorState'
import { Icon } from '../../components/icons'
import JobGate from '../../components/JobGate'
import { LoadingState } from '../../components/LoadingState'
import { buttonClasses, cx } from '../../components/styles'
import { Card, PageHeader, Pill } from '../../components/ui'
import { OutputLine } from '../parity/OutputsPanel'

const names: Record<VerifyTarget, string> = { python: 'Python', java: 'Java' }

export default function VerifyPage() {
  const { jobId } = useParams()
  return (
    <>
      <PageHeader
        eyebrow={jobId ? `Run ${jobId}` : undefined}
        title="Verify new code"
        subtitle="Choose a language. We compile the original COBOL and run it again next to the new code, right now, and show what was started and what it printed. Saved results are not used."
      />
      {jobId ? (
        <JobGate key={jobId} jobId={jobId}>{(job) => <VerifyTool job={job} />}</JobGate>
      ) : (
        <PickRun />
      )}
    </>
  )
}

function PickRun() {
  const runs = useRuns()
  const navigate = useNavigate()
  if (runs.isPending) return <LoadingState label="Loading your runs..." />
  if (runs.isError) return <ErrorState error={runs.error} onRetry={() => void runs.refetch()} />
  const done = runs.data.jobs.filter((run) => run.status === 'done')
  if (!done.length) {
    return <EmptyState title="No finished runs yet" hint="Upload a COBOL program first. When the run finishes, you can verify its code here." />
  }
  return (
    <Card className="max-w-2xl p-6">
      <label htmlFor="verify-run" className="text-sm font-semibold">Which run do you want to verify?</label>
      <select
        id="verify-run"
        value=""
        onChange={(event) => void navigate(`/jobs/${encodeURIComponent(event.target.value)}/verify`)}
        className="mt-2 w-full rounded-xl border border-neutral-300 bg-white px-3 py-2.5 text-sm"
      >
        <option value="" disabled>Choose a finished run</option>
        {done.map((run) => (
          <option key={run.job_id} value={run.job_id}>
            {[run.program, run.records ? `${run.records} records` : null, run.created_at ? new Date(run.created_at).toLocaleString() : null, run.job_id]
              .filter(Boolean)
              .join(' · ')}
          </option>
        ))}
      </select>
    </Card>
  )
}

function VerifyTool({ job }: { job: Job }) {
  const verify = useVerify()
  const outputs = useOutputs(job.job_id)
  const [ownRecord, setOwnRecord] = useState('')
  const [drafts, setDrafts] = useState<Partial<Record<VerifyTarget, string>>>({})
  const [editing, setEditing] = useState<VerifyTarget | null>(null)
  const sample = outputs.data?.rows[0]?.input
  const original: Record<VerifyTarget, string> = {
    python: (job.review?.state === 'edited' ? job.review.edited_code : null) ?? job.python_code ?? '',
    java: job.java?.java_code ?? '',
  }
  const changed = (target: VerifyTarget) => drafts[target] !== undefined && drafts[target] !== original[target]
  const running = verify.isPending ? verify.variables.target : null
  const available: Record<VerifyTarget, boolean> = { python: Boolean(original.python), java: Boolean(original.java) }
  const wrongWidth = Boolean(ownRecord && sample && ownRecord.length !== sample.length)

  return (
    <div className="space-y-6">
      <Card className="p-6">
        <div className="flex flex-wrap items-baseline justify-between gap-2">
          <label htmlFor="own-record" className="font-semibold">Add your own test record (optional)</label>
          {sample ? (
            <button type="button" onClick={() => setOwnRecord(sample)} className="text-sm font-medium text-orange-700 underline">
              Start from record 1
            </button>
          ) : null}
        </div>
        <p id="own-record-help" className="mt-1 text-sm text-neutral-600">
          Change some digits, so the result cannot have been prepared. All the uploaded records run too.
        </p>
        <input
          id="own-record"
          aria-describedby="own-record-help own-record-width"
          value={ownRecord}
          onChange={(event) => setOwnRecord(event.target.value)}
          spellCheck={false}
          autoComplete="off"
          placeholder={sample}
          className="mt-3 w-full rounded-xl border border-neutral-300 bg-white px-3 py-2.5 font-mono text-sm placeholder:text-neutral-400"
        />
        <p id="own-record-width" className={cx('mt-1.5 text-xs', wrongWidth ? 'font-medium text-rose-700' : 'text-neutral-500')}>
          {sample ? `${ownRecord.length} of ${sample.length} characters` : ' '}
        </p>
      </Card>

      <Card className="overflow-hidden">
        <section aria-label="Change the code" className="p-6">
          <h2 className="font-semibold">Change the code (optional)</h2>
          <p className="mt-1 text-sm text-neutral-600">
            Break it on purpose: change a number and verify. Your change is used only for this check and is never saved.
          </p>
          <div className="mt-4 flex flex-wrap items-center gap-3">
            {(['python', 'java'] as const).map((target) => (
              <button
                key={target}
                type="button"
                aria-expanded={editing === target}
                disabled={!available[target]}
                onClick={() => setEditing(editing === target ? null : target)}
                className={buttonClasses.secondary}
              >
                {editing === target ? `Close ${names[target]}` : `Edit ${names[target]}`}
              </button>
            ))}
            {(['python', 'java'] as const).filter(changed).map((target) => (
              <span key={target} className="flex items-center gap-2">
                <Pill tone="amber">{names[target]} changed</Pill>
                <button
                  type="button"
                  onClick={() => setDrafts({ ...drafts, [target]: undefined })}
                  className="text-sm font-medium text-orange-700 underline"
                >
                  {`Undo ${names[target]} changes`}
                </button>
              </span>
            ))}
          </div>
        </section>
        {editing ? (
          <div className="border-t border-neutral-200">
            <CodePanel
              key={editing}
              language={editing}
              code={drafts[editing] ?? original[editing]}
              readOnly={false}
              onChange={(code) => setDrafts((all) => ({ ...all, [editing]: code }))}
              height="380px"
            />
          </div>
        ) : null}
      </Card>

      <div className="grid gap-4 sm:grid-cols-2">
        {(['python', 'java'] as const).map((target) => (
          <button
            key={target}
            type="button"
            disabled={!available[target] || verify.isPending || wrongWidth}
            onClick={() => verify.mutate({ jobId: job.job_id, target, ownRecord: ownRecord || undefined, code: changed(target) ? drafts[target] : undefined })}
            className={cx(buttonClasses.primary, 'justify-start gap-4 rounded-2xl p-5 text-left')}
          >
            <Icon name={running === target ? 'repair' : 'code'} className={cx('h-6 w-6 shrink-0', running === target && 'animate-spin')} />
            <span>
              <span className="block text-lg">{`Verify ${names[target]}`}</span>
              <span className="block text-xs font-normal opacity-80">
                {!available[target]
                  ? target === 'java' && job.java?.status === 'running'
                    ? 'The Java version is still being written'
                    : `This run has no ${names[target]} version`
                  : changed(target)
                    ? 'Runs your changed copy'
                    : target === 'java'
                      ? 'Compile it, run it, compare with COBOL'
                      : 'Run it, compare with COBOL'}
              </span>
            </span>
          </button>
        ))}
      </div>

      <div aria-live="polite">
        {running ? (
          <LoadingState label={`Compiling the COBOL and running it next to the ${names[running]}...`} />
        ) : verify.isError ? (
          <ErrorState error={verify.error} hint={verify.error.code === 'INVALID_INPUT' ? null : undefined} />
        ) : verify.data ? (
          <Result result={verify.data} />
        ) : null}
      </div>
    </div>
  )
}

function Result({ result }: { result: Verification }) {
  const language = names[result.target]
  const name = result.changed ? `Your changed ${language}` : language
  const passed = result.matched === result.records
  const own = result.rows.find((row) => row.own)
  return (
    <section aria-label="Verification result" className="space-y-6">
      <div className={cx('flex gap-4 rounded-2xl border p-5', passed ? 'border-emerald-200 bg-emerald-50 text-emerald-900' : 'border-rose-200 bg-rose-50 text-rose-900')}>
        <span className={cx('grid h-10 w-10 shrink-0 place-items-center rounded-xl text-white', passed ? 'bg-emerald-600' : 'bg-rose-600')}>
          <Icon name={passed ? 'check' : 'x'} className="h-5 w-5" />
        </span>
        <div className="min-w-0">
          <h2 className="text-lg font-semibold">
            {result.error
              ? `${name} could not run`
              : passed
                ? `${name} verified on ${result.records} test inputs just now`
                : `${name} did not match COBOL on ${result.records - result.matched} of ${result.records} test inputs`}
          </h2>
          <p className="mt-1 text-sm">
            {result.error
              ? `It stopped with an error, so there is nothing to compare: ${result.error}`
              : `${result.matched} of ${result.records} matched, every field compared exactly.`}
            {own && !result.error ? ` Your own record ${own.match ? 'matched' : 'did not match'}.` : ''}
          </p>
          {result.changed ? <p className="mt-1 text-sm">The saved code is untouched.</p> : null}
        </div>
      </div>

      <Card className="overflow-hidden">
        <div className="px-5 py-4">
          <h2 className="font-semibold">What just ran</h2>
          <p className="mt-1 text-sm text-neutral-600">
            Each row is a real program started on the server. Verify again and the process IDs and times change.
          </p>
        </div>
        <div className="overflow-x-auto">
          <table aria-label="What just ran" className="w-full text-left text-sm">
            <thead className="border-y border-neutral-200 bg-neutral-50 text-xs text-neutral-500">
              <tr>
                {['Step', 'Command', 'Started', 'Process ID', 'Took', 'Exit code'].map((heading) => (
                  <th key={heading} className="px-5 py-2 font-medium whitespace-nowrap">{heading}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {result.steps.map((step) => (
                <tr key={step.label} data-testid="verify-step" className="border-b border-neutral-100 align-top">
                  <td className="px-5 py-3 font-medium whitespace-nowrap">{step.label}</td>
                  <td className="min-w-56 px-5 py-3 font-mono text-xs leading-5 break-words">{step.command}</td>
                  <td className="px-5 py-3 whitespace-nowrap tabular-nums">{new Date(step.started_at).toLocaleTimeString()}</td>
                  <td className="px-5 py-3 tabular-nums">{step.pid}</td>
                  <td className="px-5 py-3 whitespace-nowrap tabular-nums">{step.seconds.toFixed(2)} s</td>
                  <td className="px-5 py-3">
                    <Pill tone={step.exit_code === 0 ? 'emerald' : 'rose'}>{step.exit_code ?? 'stopped'}</Pill>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <dl className="grid gap-x-8 gap-y-3 px-5 py-4 text-sm sm:grid-cols-2">
          <Fact label="COBOL compiler" value={result.cobol_runtime} />
          <Fact label={`${language} version`} value={result.port_runtime} />
          <Fact label={`Fingerprint of the ${language} code that ran (SHA-256)`} value={result.code_sha256} wide />
        </dl>
      </Card>

      {result.error ? null : (
      <Card className="overflow-hidden">
        <div className="px-5 py-4">
          <h2 className="font-semibold">What the programs printed</h2>
          <p className="mt-1 text-sm text-neutral-600">
            {`Showing ${result.rows.length} of ${result.records} records: the first few, any that differ${own ? ', and your own' : ''}.`}
          </p>
        </div>
        <ul className="divide-y divide-neutral-200 border-t border-neutral-200">
          {result.rows.map((row) => (
            <li key={row.record} data-testid="verify-row" className={cx('space-y-1.5 px-5 py-4', row.own && 'bg-orange-50')}>
              <div className="flex flex-wrap items-center gap-2 text-sm">
                <span className="font-semibold">{row.own ? 'Your record' : `Record ${row.record}`}</span>
                <Pill tone={row.match ? 'emerald' : 'rose'}>{row.match ? 'match' : 'different'}</Pill>
              </div>
              <dl className="grid grid-cols-[4.5rem_minmax(0,1fr)] gap-x-3 gap-y-1 font-mono text-xs leading-5 break-all">
                <dt className="font-sans text-neutral-500">Input</dt>
                <dd>{row.input}</dd>
                <dt className="font-sans text-neutral-500">COBOL</dt>
                <dd><OutputLine line={row.cobol} diffFields={row.diff_fields} side="cobol" /></dd>
                <dt className="font-sans text-neutral-500">{language}</dt>
                <dd><OutputLine line={row.output} diffFields={row.diff_fields} side="port" /></dd>
              </dl>
            </li>
          ))}
        </ul>
      </Card>
      )}
    </section>
  )
}

function Fact({ label, value, wide }: { label: string; value: string; wide?: boolean }) {
  return (
    <div className={cx('min-w-0', wide && 'sm:col-span-2')}>
      <dt className="text-xs text-neutral-500">{label}</dt>
      <dd className="mt-0.5 font-mono text-xs break-all">{value}</dd>
    </div>
  )
}
