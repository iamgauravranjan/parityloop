"""Pydantic models that mirror contract/openapi.yaml exactly (snake_case, money as strings)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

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


class RecordOutput(BaseModel):
    record: int
    input: str
    cobol: str | None  # None when the program printed no line for this record
    python: str | None
    match: bool  # COBOL and Python agree
    diff_fields: list[str]
    java: str | None = None
    java_match: bool | None = None  # None until the Java port has run
    java_diff_fields: list[str] | None = None


class RunOutputs(BaseModel):
    records: int
    matched: int
    python_error: str | None  # set when the final Python crashed or timed out
    java_matched: int | None = None  # None until the Java port has run
    java_error: str | None = None
    rows: list[RecordOutput]


class RuleCheck(BaseModel):
    """One business rule: where it lives in both programs, and how the records that ran it compared."""

    id: str
    cobol_lines: list[int]
    fields: list[str]  # output fields these COBOL lines can change
    python_lines: list[int]  # suggested, matched on shared constants and names
    python_function: str | None
    records: int  # records that executed the COBOL lines
    failed_records: int
    status: Literal['passed', 'failed', 'not_tested']


class BranchCheck(BaseModel):
    line: int
    condition: str
    label: str
    measurable: bool  # False when the trace cannot tell this branch from its siblings
    covered: bool
    uploaded_records: int
    generated_records: int


class BoundaryCheck(BaseModel):
    line: int
    condition: str
    records: list[int]  # the two generated records on either side, empty when not found
    inputs: list[str]
    status: Literal['passed', 'failed', 'not_found']


class TrapExample(BaseModel):
    source: Literal['uploaded', 'generated']
    record: int
    input: str
    cobol: str  # what the COBOL printed
    missed: str  # what the same program prints when this trap is ignored


class TrapCheck(BaseModel):
    """One place where COBOL hides a money bug, and whether the port got it right."""

    line: int
    type: str
    severity: Literal['low', 'medium', 'high']
    code: str
    cobol_does: str
    naive_does: str
    found_by: Literal['analysis', 'scan', 'both']
    measured: bool  # True when a copy of the COBOL without this behaviour was run
    hit_records: int  # tested records that ran this line
    uploaded_records: int  # uploaded records whose output changes when the trap is missed
    generated_records: int
    failed_records: int  # triggering records (or hits, when not measured) the final Python got wrong
    first_attempt_failed: int  # the same for the first, unrepaired Python
    status: Literal['passed', 'failed', 'not_triggered', 'not_tested']
    example: TrapExample | None


class LogicReport(BaseModel):
    traps: list[TrapCheck] = []
    rules: list[RuleCheck]
    branches_total: int
    branches_covered: int
    branches: list[BranchCheck]
    boundaries: list[BoundaryCheck]
    generated: RunOutputs | None  # outputs on the generated tests, None when there are none
    note: str | None


class Attempt(BaseModel):
    n: int
    status: Literal['passed', 'failed']
    tokens: int
    seconds: float
    cost_usd: str
    python_code: str | None = None
    java_code: str | None = None


class CachedResult(BaseModel):
    """Set when Gemini failed and a port it made earlier was used, and run again, instead."""

    model: str
    saved_at: str
    code: str  # the error Gemini failed with
    message: str


class Fallback(BaseModel):
    """Set when the main Gemini model could not answer and something else wrote the code instead."""

    kind: Literal['backup_model', 'offline']
    model: str  # what wrote the code
    code: str  # the error the main model failed with
    message: str


class WorstRecord(BaseModel):
    record: int
    field: str
    cobol: str
    python: str
    difference: str


class FieldImpact(BaseModel):
    field: str
    records: int
    total: str


class MoneyImpact(BaseModel):
    """What the first, unrepaired Python would have got wrong on the uploaded records."""

    records: int
    wrong_records: int
    total: str  # each wrong record counted once, with its largest difference
    largest: WorstRecord | None = None
    fields: list[FieldImpact]
    unreadable_records: int  # wrong records with no money amount to compare, such as after a crash


class SourceFiles(BaseModel):
    cobol_name: str
    cobol_sha256: str
    input_name: str
    input_sha256: str


class JavaPort(BaseModel):
    """The same program ported to Java and checked against the same COBOL outputs."""

    status: Literal['running', 'passed', 'failed', 'error']
    java_code: str | None = None
    parity: Parity | None = None
    generated_parity: Parity | None = None
    attempts: list[Attempt] | None = None
    cached: CachedResult | None = None
    fallback: Fallback | None = None
    error: ApiErrorBody | None = None  # set when status is error


class VerifyRequest(BaseModel):
    target: Literal['python', 'java']
    own_record: str | None = None  # one extra record typed by the person checking
    code: str | None = Field(None, max_length=200_000)  # a changed copy, run for this check only and never saved


class VerifyStep(BaseModel):
    """One process that was really started."""

    label: str
    command: str
    pid: int
    started_at: str
    seconds: float
    exit_code: int | None  # None when it was stopped for taking too long


class VerifyRow(BaseModel):
    record: int
    input: str
    cobol: str | None
    output: str | None
    match: bool
    diff_fields: list[str]
    own: bool


class Verification(BaseModel):
    """A fresh run of the COBOL and one port, with the evidence that it happened."""

    target: Literal['python', 'java']
    checked_at: str
    changed: bool  # True when a changed copy ran instead of the run's own code
    code_sha256: str
    cobol_runtime: str
    port_runtime: str
    records: int
    matched: int
    error: str | None
    steps: list[VerifyStep]
    rows: list[VerifyRow]  # the first few, every mismatch up to a limit, and the person's own record


class TestCase(BaseModel):
    """One input with its known answer, worked out from the rules."""

    name: str
    why: str
    input: str
    expected: dict[str, str]
    own: bool = False


class TestCaseList(BaseModel):
    cases: list[TestCase]
    fields: list[str]  # what the program prints, for a person's own case
    sample_record: str | None


class OwnCase(BaseModel):
    input: str = Field(max_length=2000)
    expected: dict[str, str]  # fields left out are not checked


class RunTestsRequest(BaseModel):
    own: OwnCase | None = None


class CaseOutput(BaseModel):
    output: str | None
    passed: bool
    wrong_fields: list[str]


class TestResult(BaseModel):
    case: TestCase
    outputs: dict[Literal['cobol', 'python', 'java'], CaseOutput]


class ProgramScore(BaseModel):
    program: Literal['cobol', 'python', 'java']
    passed: int
    total: int
    error: str | None


class TestReport(BaseModel):
    """The COBOL and both ports, run now on the same cases."""

    ran_at: str
    programs: list[ProgramScore]
    results: list[TestResult]
    steps: list[VerifyStep]


class Review(BaseModel):
    state: Literal['pending', 'accepted', 'edited', 'rejected'] = 'pending'
    edited_code: str | None = None
    decided_at: str | None = None
    decided_by: str | None = None  # the name typed at sign-in, not a checked identity


class ReviewRequest(BaseModel):
    decision: Literal['accept', 'edit', 'reject']
    edited_code: str | None = None


class Job(BaseModel):
    job_id: str
    status: JobStatus
    created_at: str | None = None
    created_by: str | None = None  # the name typed at sign-in, not a checked identity
    model: str | None = None
    cobol_source: str | None = None
    python_code: str | None = None
    rules: list[Rule] | None = None
    traps: list[Trap] | None = None
    parity: Parity | None = None  # on the uploaded records
    generated_parity: Parity | None = None  # on the generated branch and boundary tests
    attempts: list[Attempt] | None = None
    java: JavaPort | None = None
    money_impact: MoneyImpact | None = None
    cached: CachedResult | None = None
    fallback: Fallback | None = None
    source_files: SourceFiles | None = None
    review: Review | None = None
    error: ApiErrorBody | None = None


class JobSummary(BaseModel):
    """One row of the runs list: no code and no records."""

    job_id: str
    status: JobStatus
    program: str
    created_at: str | None = None
    created_by: str | None = None
    model: str | None = None
    records: int | None = None
    matched: int | None = None
    generated_passed: bool | None = None  # the generated branch and boundary tests
    attempts: int = 0
    cost_usd: str | None = None  # Python and Java attempts together; admins only
    review_state: Literal['pending', 'accepted', 'edited', 'rejected'] = 'pending'
    decided_by: str | None = None
    decided_at: str | None = None
    error: str | None = None


class JobList(BaseModel):
    jobs: list[JobSummary]


class Activity(BaseModel):
    at: str
    person: str | None = None
    action: Literal['started', 'finished', 'failed', 'accepted', 'accepted_with_edits', 'rejected']
    job_id: str
    program: str


class ActivityList(BaseModel):
    activity: list[Activity]


class JobCreated(BaseModel):
    job_id: str
    status: JobStatus


class Health(BaseModel):
    ok: bool
    cobc: bool  # GnuCOBOL found on the server
    ai: str  # model name
    ai_mode: Literal['gemini', 'offline_fake', 'unavailable']


class EvalRow(BaseModel):
    name: str
    parity_percent: str
    failing_cases: int
    seconds: float
    tokens: int
    cost_usd: str


class Evaluation(BaseModel):
    runs: list[EvalRow]
