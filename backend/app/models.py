"""Pydantic models that mirror contract/openapi.yaml exactly (snake_case, money as strings)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

JobStatus = Literal['queued', 'running', 'done', 'failed']


class ErrorDetail(BaseModel):
    code: str
    message: str
    retryable: bool


class ApiErrorBody(BaseModel):
    error: ErrorDetail


class Rule(BaseModel):
    id: str
    text: str
    cobol_lines: list[int]
    needs_review: bool
    reason: str | None = None


class Trap(BaseModel):
    line: int
    type: str
    severity: Literal['low', 'medium', 'high']


class Failure(BaseModel):
    record: int
    field: str
    expected: str
    got: str
    shrunk: bool = False


class Parity(BaseModel):
    records: int
    matched: int
    failures: list[Failure]


class Attempt(BaseModel):
    n: int
    status: Literal['passed', 'failed']
    tokens: int
    seconds: float
    cost_usd: str
    python_code: str | None = None


class Review(BaseModel):
    state: Literal['pending', 'accepted', 'edited', 'rejected'] = 'pending'
    edited_code: str | None = None


class ReviewRequest(BaseModel):
    decision: Literal['accept', 'edit', 'reject']
    edited_code: str | None = None


class Job(BaseModel):
    job_id: str
    status: JobStatus
    created_at: str | None = None
    model: str | None = None
    cobol_source: str | None = None
    python_code: str | None = None
    rules: list[Rule] | None = None
    traps: list[Trap] | None = None
    parity: Parity | None = None
    attempts: list[Attempt] | None = None
    review: Review | None = None
    error: ApiErrorBody | None = None


class JobCreated(BaseModel):
    job_id: str
    status: JobStatus


class EvalRow(BaseModel):
    name: str
    parity_percent: str
    failing_cases: int
    seconds: float
    tokens: int
    cost_usd: str


class Evaluation(BaseModel):
    runs: list[EvalRow]
