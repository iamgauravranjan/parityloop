import { afterAll, beforeAll, describe, expect, it, vi } from "vitest";
import { setupServer } from "msw/node";
import { handlers } from "./mocks/handlers";
import { createJob, getJob, getLatestEvaluation, reviewJob } from "./client";

const server = setupServer(...handlers);

beforeAll(() => {
  vi.stubEnv("VITE_API_BASE_URL", "http://localhost:8000");
  server.listen();
});

afterAll(() => {
  server.close();
  vi.unstubAllEnvs();
});

describe("api client against mocks", () => {
  it("returns a finished job that matches the contract", async () => {
    const job = await getJob("j_success");
    expect(job.status).toBe("done");
    expect(job.parity?.matched).toBe(500);
  });

  it("shows failures for the failed repair job", async () => {
    const job = await getJob("j_repair_failed");
    expect(job.parity?.failures.length).toBe(3);
    expect(job.attempts?.length).toBe(3);
  });

  it("raises NOT_FOUND for an unknown job", async () => {
    await expect(getJob("nope")).rejects.toMatchObject({ code: "NOT_FOUND", status: 404 });
  });

  it("raises INVALID_INPUT for a bad file", async () => {
    const bad = new File(["x"], "bad.cob");
    const input = new File(["x"], "in.dat");
    await expect(createJob(bad, input)).rejects.toMatchObject({
      code: "INVALID_INPUT",
      retryable: false,
    });
  });

  it("raises a retryable error on rate limit", async () => {
    const limited = new File(["x"], "limit.cob");
    const input = new File(["x"], "in.dat");
    await expect(createJob(limited, input)).rejects.toMatchObject({
      code: "GEMINI_RATE_LIMIT",
      retryable: true,
    });
  });

  it("records a review decision", async () => {
    const job = await reviewJob("j_success", "accept");
    expect(job.review?.state).toBe("accepted");
  });

  it("returns the evaluation table", async () => {
    const evaluation = await getLatestEvaluation();
    expect(evaluation.runs.length).toBe(2);
  });
});