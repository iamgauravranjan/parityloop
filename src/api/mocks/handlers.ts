import { delay, http, HttpResponse } from 'msw'
import success from '../../../contract/fixtures/success.json'
import repairSuccess from '../../../contract/fixtures/repair-success.json'
import repairFailed from '../../../contract/fixtures/repair-failed.json'
import invalidInput from '../../../contract/fixtures/invalid-input.json'
import rateLimit from '../../../contract/fixtures/rate-limit.json'
import logic from '../../../contract/fixtures/logic.json'
import timeout from '../../../contract/fixtures/timeout.json'
import { jobSchema } from '../schemas'
import { mockOutputs, mockTestCases, mockTestReport, mockVerification } from './outputs'
import type { Activity, Evaluation, Job, JobSummary, OwnCase, Review, VerifyTarget } from '../schemas'

const fixtures: Record<string, Job> = {
  j_success: jobSchema.parse(success),
  j_repair_success: jobSchema.parse(repairSuccess),
  j_repair_failed: jobSchema.parse(repairFailed),
  j_cached: jobSchema.parse({
    ...repairSuccess,
    job_id: 'j_cached',
    cached: {
      model: 'gemini-3.8-flash',
      saved_at: '2026-12-12T10:05:00Z',
      code: 'GEMINI_UNAVAILABLE',
      message: 'Gemini is overloaded right now.',
    },
  }),
  j_offline: jobSchema.parse({
    ...repairSuccess,
    job_id: 'j_offline',
    model: 'Offline practice mode (not Gemini)',
    fallback: {
      kind: 'offline',
      model: 'Offline practice mode (not Gemini)',
      code: 'GEMINI_RATE_LIMIT',
      message: "Gemini's daily free quota is used up.",
    },
  }),
  j_backup: jobSchema.parse({
    ...repairSuccess,
    job_id: 'j_backup',
    model: 'gemini-3.1-flash-lite',
    fallback: {
      kind: 'backup_model',
      model: 'gemini-3.1-flash-lite',
      code: 'GEMINI_RATE_LIMIT',
      message: "Gemini's daily free quota is used up.",
    },
  }),
  j_gemini_down: jobSchema.parse({
    job_id: 'j_gemini_down',
    status: 'failed',
    error: { error: { code: 'GEMINI_UNAVAILABLE', message: 'Gemini is overloaded right now.', retryable: true } },
  }),
}

const evaluation: Evaluation = {
  runs: [
    {
      name: 'One-shot Gemini baseline (mock numbers)',
      parity_percent: '94.2',
      failing_cases: 29,
      seconds: 4.1,
      tokens: 1790,
      cost_usd: '0.0030',
    },
    {
      name: 'ParityLoop (mock numbers)',
      parity_percent: '100.0',
      failing_cases: 0,
      seconds: 9.8,
      tokens: 4200,
      cost_usd: '0.0071',
    },
  ],
}

const started = new Map<string, number>()
const reviews = new Map<string, Review>()

const notFound = {
  error: { code: 'NOT_FOUND', message: 'Job not found.', retryable: false },
}

const owners: Record<string, string> = { j_success: 'Asha', j_repair_success: 'Ravi', j_repair_failed: 'Asha' }

function summary(job: Job): JobSummary {
  const review = reviews.get(job.job_id) ?? job.review
  return {
    job_id: job.job_id,
    status: job.status,
    program: 'INTCALC',
    created_at: job.created_at,
    created_by: owners[job.job_id],
    model: job.model,
    records: job.parity?.records,
    matched: job.parity?.matched,
    attempts: job.attempts?.length ?? 0,
    cost_usd: job.attempts?.[0]?.cost_usd ?? '0',
    review_state: review?.state ?? 'pending',
    decided_by: review?.decided_by,
    decided_at: review?.decided_at,
    error: job.error?.error.message,
  }
}

// The mocks do not refuse other people's runs; the real server does.
function user(request: Request) {
  return {
    name: decodeURIComponent(request.headers.get('X-User-Name') ?? ''),
    admin: request.headers.get('X-User-Role') === 'admin',
  }
}

const activity: Activity[] = [
  { at: '2026-12-28T10:07:00Z', person: 'Meera', action: 'accepted', job_id: 'j_repair_success', program: 'INTCALC' },
  { at: '2026-12-28T10:05:00Z', person: 'Ravi', action: 'finished', job_id: 'j_repair_success', program: 'INTCALC' },
  { at: '2026-12-28T10:04:00Z', person: 'Ravi', action: 'started', job_id: 'j_repair_success', program: 'INTCALC' },
]

export const handlers = [
  http.get('*/api/v1/jobs', ({ request }) => {
    const { name, admin } = user(request)
    const all = Object.values(fixtures).map(summary)
    const mine = all.filter((run) => run.created_by?.toLowerCase() === name.toLowerCase())
    return HttpResponse.json({ jobs: admin ? all : mine.map((run) => ({ ...run, cost_usd: undefined })) })
  }),

  http.get('*/api/v1/activity', ({ request }) =>
    user(request).admin
      ? HttpResponse.json({ activity })
      : HttpResponse.json(
          { error: { code: 'FORBIDDEN', message: 'Only an admin can see the activity history.', retryable: false } },
          { status: 403 },
        ),
  ),

  http.post('*/api/v1/jobs', async ({ request }) => {
    const form = await request.formData()
    const file = form.get('cobol_file')
    const name = file instanceof Blob && 'name' in file ? String(file.name).toLowerCase() : ''

    if (name.includes('bad')) return HttpResponse.json(invalidInput, { status: 400 })
    if (name.includes('limit')) return HttpResponse.json(rateLimit, { status: 429 })

    let jobId = 'j_success'
    if (name.includes('slow')) jobId = 'j_timeout'
    else if (name.includes('cached')) jobId = 'j_cached'
    else if (name.includes('down')) jobId = 'j_gemini_down'
    else if (name.includes('fail')) jobId = 'j_repair_failed'
    else if (name.includes('repair')) jobId = 'j_repair_success'

    owners[jobId] = user(request).name
    started.set(jobId, Date.now())
    reviews.delete(jobId)
    return HttpResponse.json({ job_id: jobId, status: 'queued' }, { status: 202 })
  }),

  http.get('*/api/v1/jobs/:jobId', async ({ params }) => {
    await delay(300)
    const jobId = String(params.jobId)
    const startedAt = started.get(jobId)
    const elapsed = startedAt === undefined ? Infinity : Date.now() - startedAt

    if (jobId === 'j_timeout') {
      if (elapsed < 3000) {
        return HttpResponse.json({
          job_id: jobId,
          status: elapsed < 1000 ? 'queued' : 'running',
        })
      }
      return HttpResponse.json(timeout, { status: 504 })
    }

    const job = fixtures[jobId]
    if (!job) return HttpResponse.json(notFound, { status: 404 })

    if (elapsed < 1500) return HttpResponse.json({ job_id: jobId, status: 'queued' })
    if (elapsed < 4000) return HttpResponse.json({ job_id: jobId, status: 'running' })

    const review = reviews.get(jobId)
    return HttpResponse.json(review ? { ...job, review } : job)
  }),

  http.get('*/api/v1/jobs/:jobId/outputs', ({ params }) => {
    const parity = fixtures[String(params.jobId)]?.parity
    if (!parity) return HttpResponse.json(notFound, { status: 404 })
    return HttpResponse.json(mockOutputs(parity))
  }),

  http.get('*/api/v1/jobs/:jobId/logic', ({ params }) =>
    params.jobId === 'j_repair_failed' ? HttpResponse.json(logic) : HttpResponse.json(notFound, { status: 404 }),
  ),

  http.get('*/api/v1/jobs/:jobId/test-cases', ({ params }) => {
    const parity = fixtures[String(params.jobId)]?.parity
    return parity ? HttpResponse.json(mockTestCases) : HttpResponse.json(notFound, { status: 404 })
  }),

  http.get('*/api/v1/jobs/:jobId/:report', ({ params }) => {
    const job = fixtures[String(params.jobId)]
    if (!job) return HttpResponse.json(notFound, { status: 404 })
    const statement = `Verified on ${job.parity?.matched ?? 0} test inputs; not a proof of equivalence.`
    if (params.report === 'report.json') return HttpResponse.json({ statement, job })
    if (params.report === 'report.html') return HttpResponse.html(`<!doctype html><title>Mock report</title><p>${statement}</p>`)
    return HttpResponse.json(notFound, { status: 404 })
  }),

  http.post('*/api/v1/jobs/:jobId/verify', async ({ params, request }) => {
    const parity = fixtures[String(params.jobId)]?.parity
    if (!parity) return HttpResponse.json(notFound, { status: 404 })
    const body = (await request.json()) as { target: VerifyTarget; own_record?: string; code?: string }
    await delay(300)
    return HttpResponse.json({ ...mockVerification(parity, body.target, body.own_record), changed: Boolean(body.code) })
  }),

  http.post('*/api/v1/jobs/:jobId/test-cases', async ({ params, request }) => {
    const parity = fixtures[String(params.jobId)]?.parity
    if (!parity) return HttpResponse.json(notFound, { status: 404 })
    const body = (await request.json()) as { own?: OwnCase }
    await delay(300)
    return HttpResponse.json(mockTestReport(parity.matched === parity.records, body.own))
  }),

  http.post('*/api/v1/jobs/:jobId/review', async ({ params, request }) => {
    const jobId = String(params.jobId)
    const job = fixtures[jobId]
    if (!job) return HttpResponse.json(notFound, { status: 404 })

    const body = (await request.json()) as {
      decision: 'accept' | 'edit' | 'reject'
      edited_code?: string
    }

    let review: Review
    if (body.decision === 'accept') review = { state: 'accepted', edited_code: null, decided_at: new Date().toISOString() }
    else if (body.decision === 'edit')
      review = { state: 'edited', edited_code: body.edited_code ?? null }
    else review = { state: 'rejected', edited_code: null }

    review.decided_by = user(request).name
    reviews.set(jobId, review)
    return HttpResponse.json({ ...job, review })
  }),

  http.get('*/api/v1/health', () =>
    HttpResponse.json({ ok: true, cobc: true, ai: 'gemini-3.8-flash', ai_mode: 'gemini' }),
  ),

  http.get('*/api/v1/evaluations/latest', async () => {
    await delay(200)
    return HttpResponse.json(evaluation)
  }),
]
