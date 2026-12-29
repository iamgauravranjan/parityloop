import { Link, useParams } from 'react-router-dom'
import { useJob } from '../../api/hooks'
import { ApiRequestError } from '../../api/client'
import { isOffline, modelLabel } from '../../api/aiModel'
import { useSession } from '../../auth/session'
import type { Job } from '../../api/schemas'
import { CachedBanner } from '../../components/CachedBanner'
import { FallbackBanner } from '../../components/FallbackBanner'
import { ErrorState } from '../../components/ErrorState'
import { Icon } from '../../components/icons'
import type { IconName } from '../../components/icons'
import { LoadingState } from '../../components/LoadingState'
import PipelineSteps from '../../components/PipelineSteps'
import type { Step, StepState } from '../../components/PipelineSteps'
import { StatusBadge } from '../../components/StatusBadge'
import { Card, Pill, StatTile } from '../../components/ui'
import { buttonClasses, cx } from '../../components/styles'
import { MoneyImpactCard } from './MoneyImpactCard'
import { ResultCharts } from './ResultCharts'
import { ReportButtons } from './ReportButtons'
import { sumDecimals } from '../attempts/sumDecimals'

function UploadAgainLink() {
  return (
    <Link to="/" className={cx(buttonClasses.secondary, 'mt-6')}>
      <Icon name="upload" className="h-4 w-4" />
      Upload another file
    </Link>
  )
}

function isVerified(job: Job): boolean {
  const parity = job.parity
  const last = job.attempts?.at(-1)
  return job.status === 'done' && last?.status === 'passed' && !!parity && parity.matched === parity.records
}

function pipelineSteps(job: Job): Step[] {
  const attempts = job.attempts ?? []
  const last = attempts.at(-1)
  const records = job.parity?.records

  let current: number
  if (job.status === 'queued') current = 0
  else if (job.status === 'running') current = attempts.length === 0 ? 1 : last?.status === 'failed' ? 3 : 2
  else current = 5

  const state = (index: number): StepState => {
    if (job.status === 'failed') {
      const failedAt = attempts.length === 0 ? 1 : 3
      if (index < failedAt) return 'done'
      return index === failedAt ? 'failed' : 'todo'
    }
    if (job.status === 'done') {
      if (index === 3) return attempts.length > 1 ? 'done' : 'skipped'
      if (index === 4) return isVerified(job) ? 'done' : 'failed'
      return 'done'
    }
    if (index < current) return index === 3 && attempts.length < 2 ? 'skipped' : 'done'
    return index === current ? 'active' : 'todo'
  }

  const repairs = Math.max(attempts.length - 1, 0)
  return [
    { label: 'Queued', detail: 'Files checked, waiting for a worker', icon: 'queue', state: state(0) },
    { label: 'Analyze & translate', detail: isOffline(job.model) ? 'Hand-written sample code, not Gemini' : 'Gemini reads rules and traps, writes Python', icon: 'spark', state: state(1) },
    {
      label: 'Compare',
      detail: records ? `${records} records, every field exact` : 'GnuCOBOL vs Python on every record',
      icon: 'scale',
      state: state(2),
    },
    {
      label: 'Repair',
      detail:
        job.status === 'running' && last?.status === 'failed'
          ? `Attempt ${attempts.length + 1}: fixing shrunk failures`
          : repairs > 0
            ? `${repairs} repair${repairs === 1 ? '' : 's'} from shrunk failures`
            : job.status === 'failed'
              ? 'Did not run: the run stopped early'
              : job.status === 'done'
                ? 'Not needed: first port matched'
                : 'Only if outputs differ',
      icon: 'repair',
      state: state(3),
    },
    {
      label: isVerified(job) || job.status !== 'done' ? 'Verified' : 'Not verified',
      detail: 'Ready for human review',
      icon: 'shield',
      state: state(4),
    },
  ]
}

function liveMessage(job: Job): string {
  const attempts = job.attempts ?? []
  if (job.status === 'queued') return 'Waiting for a worker to pick up the run...'
  if (attempts.length === 0) return 'Gemini is analysing the COBOL and writing the Python port...'
  const last = attempts.at(-1)
  if (last?.status === 'failed') return `Attempt ${last.n} found mismatches. Repairing with the simplest failing inputs...`
  return 'Comparing outputs on every record...'
}

function Verdict({ job }: { job: Job }) {
  const parity = job.parity
  const generated = job.generated_parity
  const attempts = job.attempts ?? []
  const passed = attempts.at(-1)?.status === 'passed'
  const verified = isVerified(job)
  const needsReview = (job.rules ?? []).filter((rule) => rule.needs_review).length

  return (
    <div
      className={cx(
        'rounded-2xl border p-6',
        verified ? 'border-emerald-200 bg-emerald-50 text-emerald-950' : 'border-rose-200 bg-rose-50 text-rose-950',
      )}
    >
      <div className="flex flex-wrap items-start gap-5">
        <span
          className={cx(
            'grid h-14 w-14 shrink-0 place-items-center rounded-2xl text-white',
            verified ? 'bg-emerald-600' : 'bg-rose-600',
          )}
        >
          <Icon name={verified ? 'shield' : 'alert'} className="h-7 w-7" />
        </span>
        <div className="min-w-0 flex-1 space-y-1.5">
          {parity ? (
            verified ? (
              <p className="text-2xl font-bold tracking-tight">
                Verified on {parity.records} test inputs: every output matched.
              </p>
            ) : parity.matched === parity.records && generated && generated.matched < generated.records ? (
              <p className="text-2xl font-bold tracking-tight">
                All {parity.records} uploaded records matched, but {generated.records - generated.matched} of{' '}
                {generated.records} generated boundary tests differ.
              </p>
            ) : (
              <p className="text-2xl font-bold tracking-tight">
                Outputs matched on {parity.matched} of {parity.records} test inputs.{' '}
                {parity.failures.length} mismatch{parity.failures.length === 1 ? '' : 'es'} need a look.
              </p>
            )
          ) : null}
          {verified && generated ? (
            <p className="opacity-80">
              It also matched on {generated.records} extra branch and boundary tests generated from the COBOL.
            </p>
          ) : null}
          {attempts.length > 0 ? (
            <p className="opacity-80">
              {attempts.length} attempt{attempts.length === 1 ? '' : 's'}, {passed ? 'the last one passed.' : 'none passed.'}
            </p>
          ) : null}
          <div className="flex flex-wrap gap-2 pt-2">
            {needsReview > 0 ? (
              <span className="inline-flex items-center gap-1.5 rounded-full bg-white px-3 ring-1 ring-black/10 py-1 text-xs font-semibold">
                <Icon name="user" className="h-3.5 w-3.5" />
                {needsReview} rule{needsReview === 1 ? '' : 's'} flagged for human review.
              </span>
            ) : null}
            {job.review && job.review.state !== 'pending' ? (
              <span className="inline-flex items-center gap-1.5 rounded-full bg-white px-3 ring-1 ring-black/10 py-1 text-xs font-semibold">
                <Icon name="check" className="h-3.5 w-3.5" />
                Review decision: {job.review.state}.
              </span>
            ) : null}
          </div>
        </div>
      </div>
    </div>
  )
}

function Stats({ job }: { job: Job }) {
  const admin = useSession()?.role === 'admin'
  const parity = job.parity
  const attempts = job.attempts ?? []
  const tokens = attempts.reduce((sum, a) => sum + a.tokens, 0)
  const seconds = attempts.reduce((sum, a) => sum + a.seconds, 0)
  const percent = parity && parity.records > 0 ? ((parity.matched / parity.records) * 100).toFixed(1) : '0.0'
  const allMatched = parity ? parity.matched === parity.records : false
  return (
    <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
      <StatTile
        icon="scale"
        label="Records matched"
        value={parity ? `${parity.matched} / ${parity.records}` : '-'}
        hint={`${percent} percent parity`}
        tone={allMatched ? 'good' : 'bad'}
        bar={Number(percent)}
        featured
      />
      <StatTile icon="repair" label="Attempts" value={attempts.length} hint={`${seconds.toFixed(1)} s in the loop`} />
      <StatTile
        icon="user"
        label="Rules to review"
        value={(job.rules ?? []).filter((r) => r.needs_review).length}
        hint={`${(job.rules ?? []).length} rules, ${(job.traps ?? []).length} traps found`}
        tone="warn"
      />
      {admin ? (
        <StatTile icon="coin" label={isOffline(job.model) ? 'Simulated AI cost' : 'Gemini cost'} value={`$${sumDecimals(attempts.map((a) => a.cost_usd))}`} hint={`${tokens.toLocaleString()} tokens`} />
      ) : (
        <StatTile icon="alert" label="COBOL traps" value={(job.traps ?? []).length} hint="Lines where a simple port goes wrong" />
      )}
    </div>
  )
}

const resultLinks: Array<{ to: string; title: string; text: string; icon: IconName }> = [
  { to: 'traps', title: 'COBOL trap scanner', text: 'Where this COBOL hides money bugs, and whether the port passed there.', icon: 'alert' },
  { to: 'code', title: 'Code and outputs', text: 'The COBOL, its Python and Java versions, and what each one printed.', icon: 'code' },
  { to: 'logic', title: 'Logic match', text: 'Each rule mapped to both programs, branches exercised and boundary tests.', icon: 'layers' },
  { to: 'review', title: 'Review', text: 'Rules, traps and side-by-side code. Accept, edit or reject.', icon: 'user' },
  { to: 'parity', title: 'Parity', text: 'Field-by-field comparison and any mismatching records.', icon: 'scale' },
  { to: 'attempts', title: 'Attempts', text: 'The repair loop: every attempt, its result and its code.', icon: 'repair' },
]

export default function RunPage() {
  const { jobId } = useParams()
  const job = useJob(jobId)

  if (job.isPending) return <LoadingState label="Loading the run..." />

  if (job.isError) {
    // A missing or timed-out job will not come back by asking again: offer a new upload instead.
    const final = job.error.code === 'NOT_FOUND' || job.error.code === 'TIMEOUT'
    return (
      <div className="mx-auto max-w-3xl">
        <h1 className="mb-6 text-3xl font-bold tracking-tight">Run {jobId}</h1>
        <ErrorState error={job.error} onRetry={final ? undefined : () => void job.refetch()} />
        <UploadAgainLink />
      </div>
    )
  }

  const data = job.data
  const base = `/jobs/${encodeURIComponent(data.job_id)}`
  const live = data.status === 'queued' || data.status === 'running'

  return (
    <div className="space-y-8">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <p className="mb-2 text-xs font-semibold uppercase tracking-wider text-orange-700">Verification run</p>
          <div className="flex flex-wrap items-center gap-3">
            <h1 className="text-3xl font-bold tracking-tight">Run {data.job_id}</h1>
            <StatusBadge status={data.status} />
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {data.model ? (
            <Pill tone="orange">
              <Icon name="spark" className="h-3 w-3" />
              {modelLabel(data.model)}
              {data.cached ? ' (cached)' : ''}
            </Pill>
          ) : null}
          {data.created_at ? <Pill>Started {new Date(data.created_at).toLocaleTimeString()}</Pill> : null}
        </div>
      </div>

      <CachedBanner job={data} />
      <FallbackBanner job={data} />

      <Card className="p-5 sm:p-8">
        <PipelineSteps steps={pipelineSteps(data)} />
        {live ? (
          <p className="mt-8 flex items-center justify-center gap-2 text-sm font-medium text-orange-700" aria-live="polite">
            <span className="h-2 w-2 animate-pulse rounded-full bg-orange-500" aria-hidden="true" />
            {liveMessage(data)}
          </p>
        ) : null}
      </Card>

      {data.status === 'failed' ? (
        <div>
          <ErrorState
            error={
              data.error
                ? new ApiRequestError(data.error.error.code, data.error.error.message, data.error.error.retryable, 0)
                : new Error('The run failed.')
            }
          />
          {data.error?.error.code.startsWith('GEMINI_') ? (
            <p className="mt-4 text-sm text-neutral-600">
              No backup could take over. There is no cached port of this program, and offline practice mode only knows the
              bundled samples, so nothing was converted or verified. Your COBOL and input files were accepted.
            </p>
          ) : null}
          <UploadAgainLink />
        </div>
      ) : null}

      {data.status === 'done' ? (
        <>
          <Verdict job={data} />
          <Stats job={data} />
          <ResultCharts job={data} />
          <MoneyImpactCard job={data} />
          <nav className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3" aria-label="Run results">
            {resultLinks.map((link) => (
              <Link
                key={link.to}
                to={`${base}/${link.to}`}
                className="group rounded-2xl border border-neutral-200 bg-white p-6 shadow-sm transition hover:-tranneutral-y-0.5 hover:border-orange-300 hover:shadow-md"
              >
                <span className="flex items-center justify-between">
                  <span className="grid h-10 w-10 place-items-center rounded-xl bg-orange-50 text-orange-700">
                    <Icon name={link.icon} className="h-5 w-5" />
                  </span>
                  <Icon name="arrow" className="h-5 w-5 text-neutral-300 transition group-hover:tranneutral-x-1 group-hover:text-orange-700" />
                </span>
                <span className="mt-4 block text-lg font-semibold text-neutral-900">{link.title}</span>
                <span className="mt-1 block text-sm text-neutral-500">{link.text}</span>
              </Link>
            ))}
          </nav>
          <ReportButtons jobId={data.job_id} javaRunning={data.java?.status === 'running'} />
        </>
      ) : null}
    </div>
  )
}
