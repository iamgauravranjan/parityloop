import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { createJob, getHealth, getJob, getLatestEvaluation, getOutputs, reviewJob } from './client'
import type { ApiRequestError } from './client'
import type { Evaluation, Health, Job, JobCreated, RunOutputs } from './schemas'

export function useJob(jobId: string | undefined) {
  return useQuery<Job, ApiRequestError>({
    queryKey: ['job', jobId],
    queryFn: () => getJob(jobId as string),
    enabled: Boolean(jobId),
    refetchInterval: (query) => {
      if (query.state.status === 'error') return false
      const status = query.state.data?.status
      return status === 'queued' || status === 'running' ? 1000 : false
    },
    retry: (failureCount, error) => error.retryable && failureCount < 2,
  })
}

export function useOutputs(jobId: string) {
  return useQuery<RunOutputs, ApiRequestError>({
    queryKey: ['outputs', jobId],
    queryFn: () => getOutputs(jobId),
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
