"""One job: compile and run the COBOL, port it with the Modernizer, compare, repair."""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

from .ai.interface import AIError, Analysis, Modernizer
from .config import Settings
from .errors import ApiError
from .models import ApiErrorBody, Attempt, ErrorDetail, Job, Rule, Trap
from .outputs import build_outputs
from .parity import MAX_REPORTED, Comparison, compare
from .runners.cobol import compile_program, run_program
from .runners.python import PythonRun, run_python
from .runs import run_files
from .shrink import as_failures, shrink_failures
from .store import JobStore

log = logging.getLogger('parityloop.pipeline')


@dataclass
class LoopResult:
    analysis: Analysis
    attempts: list[Attempt]
    final_code: str
    comparison: Comparison
    seconds: float
    tokens: int
    cost_usd: Decimal
    final_run: PythonRun  # what the last attempt printed


def money(value: Decimal) -> str:
    return str(value.quantize(Decimal('0.0001')))


def cobol_outputs(source: str, input_path: Path, settings: Settings) -> list[str]:
    exe = compile_program(source, settings)
    return run_program(exe, input_path, settings)


def repair_loop(
    source: str,
    records: list[str],
    input_path: Path,
    expected: list[str],
    modernizer: Modernizer,
    settings: Settings,
    max_attempts: int,
    on_attempt=None,
) -> LoopResult:
    """Runs translate, then repair until the outputs match or attempts run out."""
    started = time.monotonic()
    analysis = modernizer.analyze(source)
    tokens = analysis.usage.tokens
    cost = analysis.usage.cost_usd
    attempts: list[Attempt] = []
    translation = modernizer.translate(source, analysis)
    comparison: Comparison | None = None
    for n in range(1, max_attempts + 1):
        if n > 1:
            assert comparison is not None
            translation = modernizer.repair(source, analysis, translation.python_code, comparison.mismatches[:20])
        run_started = time.monotonic()
        run = run_python(translation.python_code, input_path, settings)
        run_seconds = time.monotonic() - run_started
        comparison = compare(records, expected, run.lines, run.error)
        if not comparison.passed and run.error is None:
            add_shrunk(comparison, source, translation.python_code, analysis, settings)
        tokens += translation.usage.tokens
        cost += translation.usage.cost_usd
        attempt = Attempt(
            n=n,
            status='passed' if comparison.passed else 'failed',
            tokens=translation.usage.tokens + (analysis.usage.tokens if n == 1 else 0),
            seconds=round(translation.usage.seconds + run_seconds, 2),
            cost_usd=money(translation.usage.cost_usd + (analysis.usage.cost_usd if n == 1 else Decimal(0))),
            python_code=translation.python_code,
        )
        attempts.append(attempt)
        if on_attempt:
            on_attempt(attempts, comparison)
        if comparison.passed:
            break
    assert comparison is not None
    return LoopResult(
        analysis, attempts, translation.python_code, comparison, time.monotonic() - started, tokens, cost, run
    )


def add_shrunk(comparison: Comparison, source: str, code: str, analysis: Analysis, settings: Settings) -> None:
    """Puts shrunk failing records first, in the report and in what repair sees."""
    try:
        shrunk = shrink_failures(source, code, analysis.input_layout, comparison.mismatches, settings)
    except ApiError:
        return
    if not shrunk:
        return
    done = {s.record for s in shrunk}
    comparison.parity.failures = as_failures(shrunk) + [f for f in comparison.parity.failures if f.record not in done]
    comparison.parity.failures = comparison.parity.failures[:MAX_REPORTED]
    comparison.mismatches = [m for s in shrunk for m in s.mismatches] + comparison.mismatches


def to_error(exc: Exception) -> ApiErrorBody:
    if isinstance(exc, ApiError):
        return ApiErrorBody(error=ErrorDetail(code=exc.code, message=exc.message, retryable=exc.retryable))
    if isinstance(exc, AIError):
        return ApiErrorBody(error=ErrorDetail(code=exc.code, message=exc.message, retryable=exc.retryable))
    log.exception('Unexpected error in job', exc_info=exc)
    return ApiErrorBody(
        error=ErrorDetail(code='GEMINI_UNAVAILABLE', message='The run failed unexpectedly. Try again.', retryable=True)
    )


def run_job(job_id: str, records: list[str], store: JobStore, modernizer: Modernizer, settings: Settings) -> None:
    def set_running(job: Job) -> None:
        job.status = 'running'
        job.model = modernizer.model_name

    store.update(job_id, set_running)
    try:
        source = store.get(job_id).cobol_source or ''
        files = run_files(job_id, settings)
        files.save_records(records)
        expected = cobol_outputs(source, files.input_path, settings)
        if len(expected) != len(records):
            raise ApiError(
                'INVALID_INPUT',
                f'The COBOL program printed {len(expected)} result lines for {len(records)} records. '
                'It must DISPLAY one FIELD=VALUE line per record.',
            )
        files.save_expected(expected)

        def show_progress(attempts: list[Attempt], comparison: Comparison) -> None:
            def change(job: Job) -> None:
                job.attempts = list(attempts)

            store.update(job_id, change)

        result = repair_loop(
            source, records, files.input_path, expected, modernizer, settings, settings.max_attempts, show_progress
        )

        files.save_outputs(build_outputs(records, expected, result.final_run.lines, result.final_run.error))

        def finish(job: Job) -> None:
            job.status = 'done'
            job.python_code = result.final_code
            job.rules = [Rule(**vars(r)) for r in result.analysis.rules]
            job.traps = [Trap(**vars(t)) for t in result.analysis.traps]
            job.parity = result.comparison.parity
            job.attempts = result.attempts

        store.update(job_id, finish)
    except Exception as exc:  # noqa: BLE001 - every failure becomes a failed job
        error = to_error(exc)

        def fail(job: Job) -> None:
            job.status = 'failed'
            job.error = error

        store.update(job_id, fail)
