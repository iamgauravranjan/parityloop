import type { z } from 'zod'
import { apiErrorSchema, evaluationSchema, healthSchema, jobCreatedSchema, jobListSchema, jobSchema, logicReportSchema, runOutputsSchema } from './schemas'
import type { Evaluation, Health, Job, JobCreated, JobList, LogicReport, RunOutputs } from './schemas'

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

// Any answer with an error status becomes an ApiRequestError.
async function send(path: string, init?: RequestInit): Promise<Response> {
  let res: Response
  try {
    res = await fetch(baseUrl() + path, init)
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

export function createJob(cobolFile: File, inputFile: File, createdBy?: string): Promise<JobCreated> {
  const form = new FormData()
  form.append('cobol_file', cobolFile)
  form.append('input_file', inputFile)
  if (createdBy) form.append('created_by', createdBy)
  return request('/api/v1/jobs', jobCreatedSchema, { method: 'POST', body: form })
}

// Without a name: every run.
export function getRuns(createdBy?: string): Promise<JobList> {
  const query = createdBy === undefined ? '' : `?created_by=${encodeURIComponent(createdBy)}`
  return request(`/api/v1/jobs${query}`, jobListSchema)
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
  decidedBy?: string,
): Promise<Job> {
  return request(`/api/v1/jobs/${encodeURIComponent(jobId)}/review`, jobSchema, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ decision, edited_code: editedCode, decided_by: decidedBy }),
  })
}

export function getLatestEvaluation(): Promise<Evaluation> {
  return request('/api/v1/evaluations/latest', evaluationSchema)
}

export function getHealth(): Promise<Health> {
  return request('/api/v1/health', healthSchema)
}
