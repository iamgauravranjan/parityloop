import type { z } from 'zod'
import { getSession } from '../auth/session'
import { activityListSchema, apiErrorSchema, evaluationSchema, healthSchema, jobCreatedSchema, jobListSchema, jobSchema, logicReportSchema, runOutputsSchema, testCaseListSchema, testReportSchema, verificationSchema } from './schemas'
import type { ActivityList, Evaluation, Health, Job, JobCreated, JobList, LogicReport, OwnCase, RunOutputs, TestCaseList, TestReport, Verification, VerifyTarget } from './schemas'

export class ApiRequestError extends Error {
  code: string
  retryable: boolean
  status: number

  constructor(code: string, message: string, retryable: boolean, status: number) {
    super(message)
    this.name = 'ApiRequestError'
    this.code = code
    this.retryable = retryable
    this.status = status
  }
}

function baseUrl(): string {
  return (import.meta.env.VITE_API_BASE_URL as string | undefined) ?? ''
}

// The server decides what to send from who is signed in. Names are encoded: headers cannot carry every script.
function withUser(init?: RequestInit): RequestInit {
  const headers = new Headers(init?.headers)
  const session = getSession()
  if (session) {
    headers.set('X-User-Name', encodeURIComponent(session.name))
    headers.set('X-User-Role', session.role)
  }
  return { ...init, headers }
}

// Any answer with an error status becomes an ApiRequestError.
async function send(path: string, init?: RequestInit): Promise<Response> {
  let res: Response
  try {
    res = await fetch(baseUrl() + path, withUser(init))
  } catch {
    throw new ApiRequestError('NETWORK_ERROR', 'Cannot reach the server.', true, 0)
  }

  if (!res.ok) {
    const body: unknown = await res.json().catch(() => null)
    const err = apiErrorSchema.safeParse(body)
    if (err.success) {
      throw new ApiRequestError(
        err.data.error.code,
        err.data.error.message,
        err.data.error.retryable,
        res.status,
      )
    }
    throw new ApiRequestError(
      'UNKNOWN_ERROR',
      `Request failed with status ${res.status}.`,
      false,
      res.status,
    )
  }
  return res
}

async function request<T>(path: string, schema: z.ZodType<T>, init?: RequestInit): Promise<T> {
  const res = await send(path, init)
  const body: unknown = await res.json().catch(() => null)
  const parsed = schema.safeParse(body)
  if (!parsed.success) {
    throw new ApiRequestError(
      'CONTRACT_MISMATCH',
      'The server response does not match the API contract.',
      false,
      res.status,
    )
  }
  return parsed.data
}

export function createJob(cobolFile: File, inputFile: File): Promise<JobCreated> {
  const form = new FormData()
  form.append('cobol_file', cobolFile)
  form.append('input_file', inputFile)
  return request('/api/v1/jobs', jobCreatedSchema, { method: 'POST', body: form })
}

// Every run for an admin, their own for a developer.
export function getRuns(): Promise<JobList> {
  return request('/api/v1/jobs', jobListSchema)
}

export function getActivity(): Promise<ActivityList> {
  return request('/api/v1/activity', activityListSchema)
}

export function getJob(jobId: string): Promise<Job> {
  return request(`/api/v1/jobs/${encodeURIComponent(jobId)}`, jobSchema)
}

export function getOutputs(jobId: string): Promise<RunOutputs> {
  return request(`/api/v1/jobs/${encodeURIComponent(jobId)}/outputs`, runOutputsSchema)
}

export function getLogic(jobId: string): Promise<LogicReport> {
  return request(`/api/v1/jobs/${encodeURIComponent(jobId)}/logic`, logicReportSchema)
}

export async function getReport(jobId: string, format: 'html' | 'json'): Promise<Blob> {
  const res = await send(`/api/v1/jobs/${encodeURIComponent(jobId)}/report.${format}`)
  return res.blob()
}

export function reviewJob(
  jobId: string,
  decision: 'accept' | 'edit' | 'reject',
  editedCode?: string,
): Promise<Job> {
  return request(`/api/v1/jobs/${encodeURIComponent(jobId)}/review`, jobSchema, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ decision, edited_code: editedCode }),
  })
}

export function verifyCode(jobId: string, target: VerifyTarget, ownRecord?: string, code?: string): Promise<Verification> {
  return request(`/api/v1/jobs/${encodeURIComponent(jobId)}/verify`, verificationSchema, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ target, own_record: ownRecord, code }),
  })
}

export function getLatestEvaluation(): Promise<Evaluation> {
  return request('/api/v1/evaluations/latest', evaluationSchema)
}

export function getHealth(): Promise<Health> {
  return request('/api/v1/health', healthSchema)
}

export function getTestCases(jobId: string): Promise<TestCaseList> {
  return request(`/api/v1/jobs/${encodeURIComponent(jobId)}/test-cases`, testCaseListSchema)
}

export function runTestCases(jobId: string, own?: OwnCase): Promise<TestReport> {
  return request(`/api/v1/jobs/${encodeURIComponent(jobId)}/test-cases`, testReportSchema, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ own }),
  })
}
