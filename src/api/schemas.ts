import { z } from 'zod'

export const apiErrorSchema = z.object({
  error: z.object({
    code: z.enum([
      'INVALID_INPUT',
      'COMPILE_ERROR',
      'GEMINI_RATE_LIMIT',
      'GEMINI_UNAVAILABLE',
      'TIMEOUT',
      'NOT_FOUND',
      'NOT_SIGNED_IN',
      'FORBIDDEN',
      'INTERNAL_ERROR',
    ]),
    message: z.string(),
    retryable: z.boolean(),
  }),
})

export const jobStatusSchema = z.enum(['queued', 'running', 'done', 'failed'])

export const ruleSchema = z.object({
  id: z.string(),
  text: z.string(),
  cobol_lines: z.array(z.number().int()),
  needs_review: z.boolean(),
  reason: z.string().nullable().optional(),
})

export const trapSchema = z.object({
  line: z.number().int(),
  type: z.string(),
  severity: z.enum(['low', 'medium', 'high']),
})

export const failureSchema = z.object({
  record: z.number().int(),
  field: z.string(),
  expected: z.string(),
  got: z.string(),
  shrunk: z.boolean(),
})

export const paritySchema = z.object({
  records: z.number().int(),
  matched: z.number().int(),
  failures: z.array(failureSchema),
})

export const recordOutputSchema = z.object({
  record: z.number().int(),
  input: z.string(),
  cobol: z.string().nullable(),
  python: z.string().nullable(),
  match: z.boolean(),
  diff_fields: z.array(z.string()),
  java: z.string().nullable().optional(),
  java_match: z.boolean().nullable().optional(),
  java_diff_fields: z.array(z.string()).nullable().optional(),
})

export const runOutputsSchema = z.object({
  records: z.number().int(),
  matched: z.number().int(),
  python_error: z.string().nullable(),
  java_matched: z.number().int().nullable().optional(),
  java_error: z.string().nullable().optional(),
  rows: z.array(recordOutputSchema),
})

export const ruleCheckSchema = z.object({
  id: z.string(),
  cobol_lines: z.array(z.number().int()),
  fields: z.array(z.string()),
  python_lines: z.array(z.number().int()),
  python_function: z.string().nullable(),
  records: z.number().int(),
  failed_records: z.number().int(),
  status: z.enum(['passed', 'failed', 'not_tested']),
})

export const branchCheckSchema = z.object({
  line: z.number().int(),
  condition: z.string(),
  label: z.string(),
  measurable: z.boolean(),
  covered: z.boolean(),
  uploaded_records: z.number().int(),
  generated_records: z.number().int(),
})

export const boundaryCheckSchema = z.object({
  line: z.number().int(),
  condition: z.string(),
  records: z.array(z.number().int()),
  inputs: z.array(z.string()),
  status: z.enum(['passed', 'failed', 'not_found']),
})

export const trapCheckSchema = z.object({
  line: z.number().int(),
  type: z.string(),
  severity: z.enum(['low', 'medium', 'high']),
  code: z.string(),
  cobol_does: z.string(),
  naive_does: z.string(),
  found_by: z.enum(['analysis', 'scan', 'both']),
  measured: z.boolean(),
  hit_records: z.number().int(),
  uploaded_records: z.number().int(),
  generated_records: z.number().int(),
  failed_records: z.number().int(),
  first_attempt_failed: z.number().int(),
  status: z.enum(['passed', 'failed', 'not_triggered', 'not_tested']),
  example: z
    .object({
      source: z.enum(['uploaded', 'generated']),
      record: z.number().int(),
      input: z.string(),
      cobol: z.string(),
      missed: z.string(),
    })
    .nullable(),
})

export const logicReportSchema = z.object({
  traps: z.array(trapCheckSchema),
  rules: z.array(ruleCheckSchema),
  branches_total: z.number().int(),
  branches_covered: z.number().int(),
  branches: z.array(branchCheckSchema),
  boundaries: z.array(boundaryCheckSchema),
  generated: runOutputsSchema.nullable(),
  note: z.string().nullable(),
})

export const attemptSchema = z.object({
  n: z.number().int(),
  status: z.enum(['passed', 'failed']),
  tokens: z.number().int(),
  seconds: z.number(),
  cost_usd: z.string(),
  python_code: z.string().optional(),
  java_code: z.string().optional(),
})

export const cachedResultSchema = z.object({
  model: z.string(),
  saved_at: z.string(),
  code: z.string(),
  message: z.string(),
})

export const fallbackSchema = z.object({
  kind: z.enum(['backup_model', 'offline']),
  model: z.string(),
  code: z.string(),
  message: z.string(),
})

export const moneyImpactSchema = z.object({
  records: z.number().int(),
  wrong_records: z.number().int(),
  total: z.string(),
  largest: z
    .object({ record: z.number().int(), field: z.string(), cobol: z.string(), python: z.string(), difference: z.string() })
    .optional(),
  fields: z.array(z.object({ field: z.string(), records: z.number().int(), total: z.string() })),
  unreadable_records: z.number().int(),
})

export const sourceFilesSchema = z.object({
  cobol_name: z.string(),
  cobol_sha256: z.string(),
  input_name: z.string(),
  input_sha256: z.string(),
})

export const javaPortSchema = z.object({
  status: z.enum(['running', 'passed', 'failed', 'error']),
  java_code: z.string().optional(),
  parity: paritySchema.optional(),
  generated_parity: paritySchema.optional(),
  attempts: z.array(attemptSchema).optional(),
  cached: cachedResultSchema.optional(),
  fallback: fallbackSchema.optional(),
  error: apiErrorSchema.optional(),
})

export const reviewSchema = z.object({
  state: z.enum(['pending', 'accepted', 'edited', 'rejected']),
  edited_code: z.string().nullable().optional(),
  decided_at: z.string().optional(),
  decided_by: z.string().optional(),
})

export const jobSchema = z.object({
  job_id: z.string(),
  status: jobStatusSchema,
  created_at: z.string().optional(),
  created_by: z.string().optional(),
  model: z.string().optional(),
  cobol_source: z.string().optional(),
  python_code: z.string().optional(),
  rules: z.array(ruleSchema).optional(),
  traps: z.array(trapSchema).optional(),
  parity: paritySchema.optional(),
  generated_parity: paritySchema.optional(),
  attempts: z.array(attemptSchema).optional(),
  money_impact: moneyImpactSchema.optional(),
  cached: cachedResultSchema.optional(),
  fallback: fallbackSchema.optional(),
  source_files: sourceFilesSchema.optional(),
  java: javaPortSchema.optional(),
  review: reviewSchema.optional(),
  error: apiErrorSchema.optional(),
})

export const jobSummarySchema = z.object({
  job_id: z.string(),
  status: jobStatusSchema,
  program: z.string(),
  created_at: z.string().optional(),
  created_by: z.string().optional(),
  model: z.string().optional(),
  records: z.number().int().optional(),
  matched: z.number().int().optional(),
  generated_passed: z.boolean().optional(),
  attempts: z.number().int(),
  cost_usd: z.string().optional(),
  review_state: z.enum(['pending', 'accepted', 'edited', 'rejected']),
  decided_by: z.string().optional(),
  decided_at: z.string().optional(),
  error: z.string().optional(),
})

export const jobListSchema = z.object({ jobs: z.array(jobSummarySchema) })

export const activitySchema = z.object({
  at: z.string(),
  person: z.string().optional(),
  action: z.enum(['started', 'finished', 'failed', 'accepted', 'accepted_with_edits', 'rejected']),
  job_id: z.string(),
  program: z.string(),
})

export const activityListSchema = z.object({ activity: z.array(activitySchema) })

export const jobCreatedSchema = z.object({
  job_id: z.string(),
  status: jobStatusSchema,
})

export const evalRowSchema = z.object({
  name: z.string(),
  parity_percent: z.string(),
  failing_cases: z.number().int(),
  seconds: z.number(),
  tokens: z.number().int(),
  cost_usd: z.string(),
})

export const healthSchema = z.object({
  ok: z.boolean(),
  cobc: z.boolean(),
  ai: z.string(),
  ai_mode: z.enum(['gemini', 'offline_fake', 'unavailable']),
})

export const evaluationSchema = z.object({
  runs: z.array(evalRowSchema),
})

export type ApiErrorBody = z.infer<typeof apiErrorSchema>
export type JobStatus = z.infer<typeof jobStatusSchema>
export type Rule = z.infer<typeof ruleSchema>
export type Trap = z.infer<typeof trapSchema>
export type Failure = z.infer<typeof failureSchema>
export type Parity = z.infer<typeof paritySchema>
export type RecordOutput = z.infer<typeof recordOutputSchema>
export type RunOutputs = z.infer<typeof runOutputsSchema>
export type RuleCheck = z.infer<typeof ruleCheckSchema>
export type BranchCheck = z.infer<typeof branchCheckSchema>
export type BoundaryCheck = z.infer<typeof boundaryCheckSchema>
export type TrapCheck = z.infer<typeof trapCheckSchema>
export type LogicReport = z.infer<typeof logicReportSchema>
export type Attempt = z.infer<typeof attemptSchema>
export type CachedResult = z.infer<typeof cachedResultSchema>
export type Fallback = z.infer<typeof fallbackSchema>
export type MoneyImpact = z.infer<typeof moneyImpactSchema>
export type JavaPort = z.infer<typeof javaPortSchema>
export type Review = z.infer<typeof reviewSchema>
export type Job = z.infer<typeof jobSchema>
export type JobSummary = z.infer<typeof jobSummarySchema>
export type JobList = z.infer<typeof jobListSchema>
export type Activity = z.infer<typeof activitySchema>
export type ActivityList = z.infer<typeof activityListSchema>
export type JobCreated = z.infer<typeof jobCreatedSchema>
export type Health = z.infer<typeof healthSchema>
export type EvalRow = z.infer<typeof evalRowSchema>
export type Evaluation = z.infer<typeof evaluationSchema>

const startedProgramSchema = z.object({
  label: z.string(),
  command: z.string(),
  pid: z.number().int(),
  started_at: z.string(),
  seconds: z.number(),
  exit_code: z.number().int().nullable(),
})

export type StartedProgram = z.infer<typeof startedProgramSchema>

export const verificationSchema = z.object({
  target: z.enum(['python', 'java']),
  checked_at: z.string(),
  changed: z.boolean(),
  code_sha256: z.string(),
  cobol_runtime: z.string(),
  port_runtime: z.string(),
  records: z.number().int(),
  matched: z.number().int(),
  error: z.string().nullable(),
  steps: z.array(startedProgramSchema),
  rows: z.array(
    z.object({
      record: z.number().int(),
      input: z.string(),
      cobol: z.string().nullable(),
      output: z.string().nullable(),
      match: z.boolean(),
      diff_fields: z.array(z.string()),
      own: z.boolean(),
    }),
  ),
})

export type Verification = z.infer<typeof verificationSchema>
export type VerifyTarget = Verification['target']

const testCaseSchema = z.object({
  name: z.string(),
  why: z.string(),
  input: z.string(),
  expected: z.record(z.string(), z.string()),
  own: z.boolean(),
})

export const testCaseListSchema = z.object({
  cases: z.array(testCaseSchema),
  fields: z.array(z.string()),
  sample_record: z.string().nullable(),
})

const caseOutputSchema = z.object({
  output: z.string().nullable(),
  passed: z.boolean(),
  wrong_fields: z.array(z.string()),
})

export const testReportSchema = z.object({
  ran_at: z.string(),
  programs: z.array(
    z.object({
      program: z.enum(['cobol', 'python', 'java']),
      passed: z.number().int(),
      total: z.number().int(),
      error: z.string().nullable(),
    }),
  ),
  results: z.array(
    z.object({
      case: testCaseSchema,
      outputs: z.object({
        cobol: caseOutputSchema.optional(),
        python: caseOutputSchema.optional(),
        java: caseOutputSchema.optional(),
      }),
    }),
  ),
  steps: z.array(startedProgramSchema),
})

export type TestCase = z.infer<typeof testCaseSchema>
export type TestCaseList = z.infer<typeof testCaseListSchema>
export type TestReport = z.infer<typeof testReportSchema>
export type OwnCase = { input: string; expected: Record<string, string> }
