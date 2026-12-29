"""ParityLoop API. Run from backend/:  uvicorn app.main:app --reload --port 8000"""

from __future__ import annotations

import hashlib
import logging
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path

from fastapi import FastAPI, File, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse

from .ai import active_ai, get_modernizer
from .ai.interface import AIError
from .cache import NoModernizer
from .cobol_source import check_records_fit, read_input_file
from .config import BACKEND_DIR, settings
from .db import database_path
from .errors import ApiError
from .evaluation import load_latest
from .models import (
    ActivityList,
    Evaluation,
    Health,
    Job,
    JobCreated,
    JobList,
    LogicReport,
    Review,
    ReviewRequest,
    RunOutputs,
    RunTestsRequest,
    SourceFiles,
    TestCaseList,
    TestReport,
    Verification,
    VerifyRequest,
)
from .parity import compare
from .people import Person, SignedIn
from .pipeline import run_job
from .report import build_report, render_html
from .runners.python import run_python
from .runs import run_files
from .store import JobStore
from .testcases import list_cases, run_cases
from .validation import check_cobol, check_records
from .verify import verify

logging.basicConfig(level=logging.INFO)

app = FastAPI(title='ParityLoop API', version='1.0.0')
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.environ.get('CORS_ORIGINS', 'http://localhost:5173,http://127.0.0.1:5173').split(','),
    allow_methods=['GET', 'POST'],
    allow_headers=['Content-Type', 'X-User-Name', 'X-User-Role'],
)

store = JobStore(database_path(settings.work_dir))
workers = ThreadPoolExecutor(max_workers=settings.max_active_jobs)


@app.exception_handler(ApiError)
async def api_error(_: Request, exc: ApiError) -> JSONResponse:
    return JSONResponse(exc.body(), status_code=exc.status)


@app.exception_handler(RequestValidationError)
async def bad_request(_: Request, exc: RequestValidationError) -> JSONResponse:
    first = exc.errors()[0] if exc.errors() else {}
    where = '.'.join(str(p) for p in first.get('loc', [])[1:]) or 'request'
    error = ApiError('INVALID_INPUT', f'Invalid {where}: {first.get("msg", "bad value")}.')
    return JSONResponse(error.body(), status_code=error.status)


@app.exception_handler(Exception)
async def unexpected(_: Request, exc: Exception) -> JSONResponse:
    logging.getLogger('parityloop').exception('Unexpected error', exc_info=exc)
    error = ApiError('INTERNAL_ERROR', 'Something went wrong on the server. Try again.', retryable=True)
    return JSONResponse(error.body(), status_code=error.status)


def dump(job: Job) -> dict:
    return job.model_dump(exclude_none=True)


@app.post('/api/v1/jobs', status_code=202, response_model=JobCreated)
async def create_job(
    person: SignedIn, cobol_file: UploadFile = File(...), input_file: UploadFile = File(...)
) -> JobCreated:
    cobol_bytes, input_bytes = await cobol_file.read(), await input_file.read()
    source = check_cobol(cobol_file.filename or '', cobol_bytes, settings.max_upload_bytes)
    records = check_records(input_bytes, settings.max_upload_bytes)
    check_records_fit(records, source, read_input_file(source))
    if store.active_count() >= settings.max_active_jobs:
        raise ApiError('GEMINI_RATE_LIMIT', 'Too many runs in progress. Retry in a moment.', retryable=True)
    try:
        modernizer = get_modernizer(with_backup=True)
    except AIError as exc:
        modernizer = NoModernizer(exc)
    names = SourceFiles(
        cobol_name=cobol_file.filename or 'program.cbl',
        cobol_sha256=hashlib.sha256(cobol_bytes).hexdigest(),
        input_name=input_file.filename or 'input.txt',
        input_sha256=hashlib.sha256(input_bytes).hexdigest(),
    )
    job = store.create(source, names, person.name)
    workers.submit(run_job, job.job_id, records, store, modernizer, settings)
    return JobCreated(job_id=job.job_id, status=job.status)


@app.get('/api/v1/jobs', response_model=JobList, response_model_exclude_none=True)
def list_jobs(person: SignedIn) -> JobList:
    """Every run for an admin; a developer gets their own, without cost."""
    if person.is_admin:
        return JobList(jobs=store.summaries())
    return JobList(jobs=[run.model_copy(update={'cost_usd': None}) for run in store.summaries(person.name)])


@app.get('/api/v1/activity', response_model=ActivityList, response_model_exclude_none=True)
def get_activity(person: SignedIn) -> ActivityList:
    if not person.is_admin:
        raise ApiError('FORBIDDEN', 'Only an admin can see the activity history.')
    return ActivityList(activity=store.activity())


def open_job(job_id: str, person: SignedIn) -> Job:
    job = store.get(job_id)  # NOT_FOUND for an unknown job
    person.check_can_open(job)
    return job


@app.get('/api/v1/jobs/{job_id}')
def get_job(job_id: str, person: SignedIn) -> JSONResponse:
    return JSONResponse(dump(open_job(job_id, person)))


@app.get('/api/v1/jobs/{job_id}/outputs', response_model=RunOutputs)
def get_outputs(job_id: str, person: SignedIn) -> RunOutputs:
    open_job(job_id, person)
    outputs = run_files(job_id, settings).outputs()
    if outputs is None:
        raise ApiError('NOT_FOUND', 'No program outputs are saved for this run. Start a new run to see them.')
    return outputs


@app.get('/api/v1/jobs/{job_id}/logic', response_model=LogicReport)
def get_logic(job_id: str, person: SignedIn) -> LogicReport:
    open_job(job_id, person)
    report = run_files(job_id, settings).logic()
    if report is None:
        raise ApiError('NOT_FOUND', 'Branch coverage was not measured for this run. Start a new run to see it.')
    return report


def _report(job_id: str, person: SignedIn) -> dict:
    job = open_job(job_id, person)
    if job.status != 'done':
        raise ApiError('INVALID_INPUT', 'The report is ready when the run is done.')
    files = run_files(job_id, settings)
    return build_report(job, files.outputs(), files.logic())


@app.get('/api/v1/jobs/{job_id}/report.json')
def get_report_json(job_id: str, person: SignedIn) -> JSONResponse:
    headers = {'Content-Disposition': f'attachment; filename="parityloop-{job_id}.json"'}
    return JSONResponse(_report(job_id, person), headers=headers)


@app.get('/api/v1/jobs/{job_id}/report.html')
def get_report_html(job_id: str, person: SignedIn) -> HTMLResponse:
    return HTMLResponse(render_html(_report(job_id, person)))


@app.post('/api/v1/jobs/{job_id}/verify', response_model=Verification)
def verify_job(job_id: str, body: VerifyRequest, person: SignedIn) -> Verification:
    """Runs the COBOL and the chosen port again, from nothing, and returns the evidence."""
    job = open_job(job_id, person)
    if job.status != 'done':
        raise ApiError('INVALID_INPUT', 'Only a finished run can be verified.')
    records = run_files(job_id, settings).records()
    return verify(job, records, body.target, body.own_record or None, settings, body.code)


def _finished(job_id: str, person: Person) -> tuple[Job, list[str], list[str]]:
    job = open_job(job_id, person)
    if job.status != 'done':
        raise ApiError('INVALID_INPUT', 'Only a finished run can be tested.')
    files = run_files(job_id, settings)
    return job, files.records(), files.expected()


@app.get('/api/v1/jobs/{job_id}/test-cases', response_model=TestCaseList)
def get_test_cases(job_id: str, person: SignedIn) -> TestCaseList:
    return list_cases(*_finished(job_id, person), settings)


@app.post('/api/v1/jobs/{job_id}/test-cases', response_model=TestReport)
def run_test_cases(job_id: str, body: RunTestsRequest, person: SignedIn) -> TestReport:
    """Runs the COBOL and both ports, from nothing, on cases whose answers are known."""
    return run_cases(*_finished(job_id, person), body.own, settings)


def check_edit(job_id: str, code: str) -> None:
    """Refuses an edit unless it gives the COBOL outputs on every saved test input."""
    files = run_files(job_id, settings)
    if not files.exists():
        raise ApiError(
            'INVALID_INPUT', 'The test inputs for this run are no longer on the server, so edits cannot be checked.'
        )
    files.restore_files()
    records = files.records()
    run = run_python(code, files.input_path, settings)
    result = compare(records, files.expected(), run.lines, run.error)
    if result.passed:
        report = files.logic()
        if report is None or report.generated is None:
            return
        # The edit must also hold on the generated branch and boundary tests.
        rows = report.generated.rows
        run = run_python(code, files.generated_path, settings)
        result = compare([r.input for r in rows], [r.cobol or '' for r in rows], run.lines, run.error)
        if result.passed:
            return
    first = result.parity.failures[0]
    raise ApiError(
        'INVALID_INPUT',
        f'Your edit gives different outputs on {result.parity.records - result.parity.matched} of '
        f'{result.parity.records} test inputs (record {first.record}, {first.field}: '
        f'expected {first.expected}, got {first.got}). The edit was not saved.',
    )


@app.post('/api/v1/jobs/{job_id}/review')
def review_job(job_id: str, body: ReviewRequest, person: SignedIn) -> JSONResponse:
    job = open_job(job_id, person)
    if job.status != 'done':
        raise ApiError('INVALID_INPUT', 'Only a finished run can be reviewed.')
    if body.decision == 'edit':
        if not (body.edited_code or '').strip():
            raise ApiError('INVALID_INPUT', 'An edit decision needs the edited code.')
        check_edit(job_id, body.edited_code or '')
    states = {'accept': 'accepted', 'edit': 'edited', 'reject': 'rejected'}

    def decide(j: Job) -> None:
        j.review = Review(
            state=states[body.decision],  # type: ignore[arg-type]
            edited_code=body.edited_code if body.decision == 'edit' else None,
            decided_at=datetime.now(UTC).isoformat(timespec='seconds').replace('+00:00', 'Z'),
            decided_by=person.name,
        )

    return JSONResponse(dump(store.update(job_id, decide)))


@app.get('/api/v1/evaluations/latest', response_model=Evaluation)
async def latest_evaluation() -> Evaluation:
    return load_latest()


@app.get('/api/v1/health', response_model=Health)
async def health() -> Health:
    mode, model = active_ai()
    return Health(ok=True, cobc=bool(settings.cobc), ai=model, ai_mode=mode)


# -- the built frontend (npm run build -> dist/), served from the same origin ------------

STATIC_DIR = Path(os.environ.get('STATIC_DIR', BACKEND_DIR.parent / 'dist')).resolve()


@app.get('/{path:path}', include_in_schema=False)
async def frontend(path: str) -> FileResponse:
    if path.startswith('api/') or not (STATIC_DIR / 'index.html').exists():
        raise ApiError('NOT_FOUND', 'Not found.')
    target = (STATIC_DIR / path).resolve()
    if path and target.is_file() and target.is_relative_to(STATIC_DIR):
        return FileResponse(target)
    return FileResponse(STATIC_DIR / 'index.html')  # client-side routes such as /jobs/j_1/review
