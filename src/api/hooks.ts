import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  createJob,
  getJob,
  getLatestEvaluation,
  reviewJob,
} from "./client";
import type { ApiRequestError } from "./client";
import type { Evaluation, Job, JobCreated } from "./schemas";

export function useJob(jobId: string | undefined) {
  return useQuery<Job, ApiRequestError>({
    queryKey: ["job", jobId],
    queryFn: () => getJob(jobId as string),
    enabled: Boolean(jobId),
    refetchInterval: (query) => {
      if (query.state.status === "error") return false;
      const status = query.state.data?.status;
      return status === "queued" || status === "running" ? 1000 : false;
    },
    retry: (failureCount, error) => error.retryable && failureCount < 2,
  });
}

export function useCreateJob() {
  return useMutation<JobCreated, ApiRequestError, { cobolFile: File; inputFile: File }>({
    mutationFn: ({ cobolFile, inputFile }) => createJob(cobolFile, inputFile),
  });
}

export function useReviewJob() {
  const queryClient = useQueryClient();
  return useMutation<
    Job,
    ApiRequestError,
    { jobId: string; decision: "accept" | "edit" | "reject"; editedCode?: string }
  >({
    mutationFn: ({ jobId, decision, editedCode }) => reviewJob(jobId, decision, editedCode),
    onSuccess: (job) => {
      queryClient.setQueryData(["job", job.job_id], job);
    },
  });
}

export function useLatestEvaluation() {
  return useQuery<Evaluation, ApiRequestError>({
    queryKey: ["evaluation", "latest"],
    queryFn: getLatestEvaluation,
    retry: (failureCount, error) => error.retryable && failureCount < 2,
  });
}