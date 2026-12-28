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
from .parity import MAX_REPORTED, Comparison, compare
from .runners.cobol import compile_program, run_program
from .runners.python import run_python
from .runners.java import run_java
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
    target: str = 'python',
) -> LoopResult:
    """Runs translate, then repair until the outputs match or attempts run out."""
    started = time.monotonic()
    analysis = modernizer.analyze(source)
    tokens = analysis.usage.tokens
    cost = analysis.usage.cost_usd
    attempts: list[Attempt] = []
    translation = modernizer.translate_java(source, analysis) if target == 'java' else modernizer.translate(source, analysis)
    comparison: Comparison | None = None
    compile_error: str | None = None
    for n in range(1, max_attempts + 1):
        if n > 1:
            previous = (translation.java_code or '') if target == 'java' else translation.python_code
            mismatches = comparison.mismatches[:20] if comparison is not None else []
            translation = (
                modernizer.repair_java(source, analysis, previous, mismatches, compile_error)
                if target == 'java'
                else modernizer.repair(source, analysis, previous, mismatches)
            )
        run_started = time.monotonic()
        code = (translation.java_code or '') if target == 'java' else translation.python_code
        try:
            run = run_java(code, input_path, settings) if target == 'java' else run_python(code, input_path, settings)
        except ApiError as exc:
            if target == 'java' and exc.code == 'COMPILE_ERROR':
                compile_error = exc.message
                if n == max_attempts:
                    raise
                continue
            raise
        compile_error = None
        run_seconds = time.monotonic() - run_started
        comparison = compare(records, expected, run.lines, run.error)
        if not comparison.passed and run.error is None:
            port_code = code
            add_shrunk(comparison, source, port_code, analysis, settings, target)
        tokens += translation.usage.tokens
        cost += translation.usage.cost_usd
        attempt = Attempt(
            n=n,
            status='passed' if comparison.passed else 'failed',
            tokens=translation.usage.tokens + (analysis.usage.tokens if n == 1 else 0),
            seconds=round(translation.usage.seconds + run_seconds, 2),
            cost_usd=money(translation.usage.cost_usd + (analysis.usage.cost_usd if n == 1 else Decimal(0))),
            python_code=translation.python_code if target != 'java' else (translation.java_code or ''),
        )
        attempts.append(attempt)
        if on_attempt:
            on_attempt(attempts, comparison)
        if comparison.passed:
            break
    assert comparison is not None
    final_code = translation.java_code or '' if target == 'java' else translation.python_code
    return LoopResult(analysis, attempts, final_code, comparison, time.monotonic() - started, tokens, cost)


def add_shrunk(comparison: Comparison, source: str, code: str, analysis: Analysis, settings: Settings,
               target: str = 'python') -> None:
    """Puts shrunk failing records first, in the report and in what repair sees."""
    try:
        shrunk = shrink_failures(source, code, analysis.input_layout, comparison.mismatches, settings, target=target)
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
