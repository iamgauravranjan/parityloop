import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { createJob, getActivity, getHealth, getJob, getLatestEvaluation, getLogic, getOutputs, getRuns, getTestCases, reviewJob, runTestCases, verifyCode } from './client'
import type { ApiRequestError } from './client'
import type { ActivityList, Evaluation, Health, Job, JobCreated, JobList, LogicReport, OwnCase, RunOutputs, TestCaseList, TestReport, Verification, VerifyTarget } from './schemas'

export function useJob(jobId: string | undefined) {
  return useQuery<Job, ApiRequestError>({
    queryKey: ['job', jobId],
    queryFn: () => getJob(jobId as string),
    enabled: Boolean(jobId),
    refetchInterval: (query) => {
      if (query.state.status === 'error') return false
      const job = query.state.data
      // The Java port keeps running after the job itself is done.
      const live = job?.status === 'queued' || job?.status === 'running' || job?.java?.status === 'running'
      return live ? 1000 : false
    },
    retry: (failureCount, error) => error.retryable && failureCount < 2,
  })
}

export function useRuns() {
  return useQuery<JobList, ApiRequestError>({
    queryKey: ['runs'],
    queryFn: getRuns,
    refetchInterval: 5000,
    retry: (failureCount, error) => error.retryable && failureCount < 2,
  })
}

export function useActivity() {
  return useQuery<ActivityList, ApiRequestError>({
    queryKey: ['activity'],
    queryFn: getActivity,
    refetchInterval: 5000,
    retry: (failureCount, error) => error.retryable && failureCount < 2,
  })
}

// Pass the Java status, so the outputs load again when the Java port finishes.
export function useOutputs(jobId: string, javaStatus?: string) {
  return useQuery<RunOutputs, ApiRequestError>({
    queryKey: ['outputs', jobId, javaStatus],
    queryFn: () => getOutputs(jobId),
    retry: (failureCount, error) => error.retryable && failureCount < 2,
  })
}

export function useLogic(jobId: string, javaStatus?: string) {
  return useQuery<LogicReport, ApiRequestError>({
    queryKey: ['logic', jobId, javaStatus],
    queryFn: () => getLogic(jobId),
    retry: (failureCount, error) => error.retryable && failureCount < 2,
  })
}

export function useCreateJob() {
  return useMutation<JobCreated, ApiRequestError, { cobolFile: File; inputFile: File }>({
    mutationFn: ({ cobolFile, inputFile }) => createJob(cobolFile, inputFile),
  })
}

export function useReviewJob() {
  const queryClient = useQueryClient()
  return useMutation<
    Job,
    ApiRequestError,
    { jobId: string; decision: 'accept' | 'edit' | 'reject'; editedCode?: string }
  >({
    mutationFn: ({ jobId, decision, editedCode }) => reviewJob(jobId, decision, editedCode),
    onSuccess: (job) => {
      queryClient.setQueryData(['job', job.job_id], job)
    },
  })
}

export function useVerify() {
  return useMutation<Verification, ApiRequestError, { jobId: string; target: VerifyTarget; ownRecord?: string; code?: string }>({
    mutationFn: ({ jobId, target, ownRecord, code }) => verifyCode(jobId, target, ownRecord, code),
  })
}

export function useTestCases(jobId: string) {
  return useQuery<TestCaseList, ApiRequestError>({
    queryKey: ['test-cases', jobId],
    queryFn: () => getTestCases(jobId),
    retry: (failureCount, error) => error.retryable && failureCount < 2,
  })
}

export function useRunTestCases() {
  return useMutation<TestReport, ApiRequestError, { jobId: string; own?: OwnCase }>({
    mutationFn: ({ jobId, own }) => runTestCases(jobId, own),
  })
}

export function useLatestEvaluation() {
  return useQuery<Evaluation, ApiRequestError>({
    queryKey: ['evaluation', 'latest'],
    queryFn: getLatestEvaluation,
    retry: (failureCount, error) => error.retryable && failureCount < 2,
  })
}

export function useHealth() {
  return useQuery<Health, ApiRequestError>({
    queryKey: ['health'],
    queryFn: getHealth,
    refetchInterval: 30_000,
    retry: 1,
  })
}
