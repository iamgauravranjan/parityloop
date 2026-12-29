"""One job: compile and run the COBOL, port it to Python and Java, compare each, repair each."""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from dataclasses import dataclass, replace
from decimal import Decimal
from pathlib import Path

from .ai import offline_backup
from .ai.interface import AIError, Analysis, Modernizer
from .cache import CachedModernizer, load, save_java, save_python
from .config import Settings
from .coverage import TestPlan, build_plan, scan_traps
from .errors import ApiError
from .logic import build_report
from .models import ApiErrorBody, Attempt, CachedResult, ErrorDetail, Fallback, JavaPort, Job, Rule, Trap
from .money import money_impact
from .outputs import build_outputs
from .parity import MAX_REPORTED, Comparison, compare
from .runners.cobol import CobolProgram
from .runners.port import PortRun, Target, run_port
from .runs import RunFiles, run_files
from .shrink import as_failures, shrink_failures
from .store import JobStore
from .traps import Probe, traps_first, with_scanned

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
    final_run: PortRun  # what the last attempt printed
    generated: Comparison | None = None  # the last attempt on the generated tests
    generated_run: PortRun | None = None
    first: tuple[Comparison, Comparison | None] | None = None  # the unrepaired port: uploaded, generated


@dataclass
class GeneratedTests:
    records: list[str]
    expected: list[str]
    path: Path


def money(value: Decimal) -> str:
    return str(value.quantize(Decimal('0.0001')))


def cobol_outputs(source: str, input_path: Path, settings: Settings) -> list[str]:
    return CobolProgram(source, settings).run(input_path)


def repair_loop(
    source: str,
    records: list[str],
    input_path: Path,
    expected: list[str],
    modernizer: Modernizer,
    settings: Settings,
    max_attempts: int,
    on_attempt=None,
    target: Target = 'python',
    analysis: Analysis | None = None,
    tests: GeneratedTests | None = None,
    probes: list[Probe] | None = None,
) -> LoopResult:
    """Runs translate, then repair until the outputs match or attempts run out.

    Pass `analysis` to reuse one that is already paid for; its cost is then not counted again.
    With `tests`, an attempt must also match on the generated branch and boundary inputs.
    With `probes`, the traps they found are named in the prompts and their records are repaired first.
    """
    started = time.monotonic()
    if analysis is None:
        analysis = modernizer.analyze(source)
        analysis_tokens, analysis_cost = analysis.usage.tokens, analysis.usage.cost_usd
    else:
        analysis_tokens, analysis_cost = 0, Decimal(0)
    tokens, cost = analysis_tokens, analysis_cost
    probes = probes or []
    known = replace(analysis, traps=with_scanned(analysis.traps, probes))
    first: tuple[Comparison, Comparison | None] | None = None
    attempts: list[Attempt] = []
    if target == 'java':
        translation = modernizer.translate_java(source, known)
    else:
        translation = modernizer.translate(source, known)
    code = translation.java_code or '' if target == 'java' else translation.python_code
    compile_error: str | None = None
    generated: Comparison | None = None
    generated_run: PortRun | None = None
    comparison: Comparison | None = None
    for n in range(1, max_attempts + 1):
        if n > 1:
            assert comparison is not None
            failing = comparison.mismatches[: 12 if generated and generated.mismatches else 20]
            failing += generated.mismatches[: 20 - len(failing)] if generated else []
            if target == 'java':
                failing = [] if compile_error else failing
                translation = modernizer.repair_java(source, known, code, failing, compile_error)
                code = translation.java_code or ''
            else:
                translation = modernizer.repair(source, known, code, failing)
                code = translation.python_code
        run_started = time.monotonic()
        compile_error = None
        try:
            run = run_port(code, input_path, settings, target)
        except ApiError as exc:
            if exc.code != 'COMPILE_ERROR':
                raise
            compile_error = exc.message  # counts as a failed attempt; repair sees the compiler's message
            run = PortRun([], compile_error)
        run_seconds = time.monotonic() - run_started
        comparison = compare(records, expected, run.lines, run.error)
        comparison.mismatches = traps_first(comparison.mismatches, [p.uploaded for p in probes])
        if not comparison.passed and run.error is None:
            add_shrunk(comparison, source, code, analysis, settings, target)
        if tests:
            generated_run = (
                PortRun([], compile_error) if compile_error else run_port(code, tests.path, settings, target)
            )
            generated = compare(tests.records, tests.expected, generated_run.lines, generated_run.error)
            generated.mismatches = traps_first(generated.mismatches, [p.generated for p in probes])
        first = first or (comparison, generated)
        passed = comparison.passed and (generated is None or generated.passed)
        tokens += translation.usage.tokens
        cost += translation.usage.cost_usd
        attempt = Attempt(
            n=n,
            status='passed' if passed else 'failed',
            tokens=translation.usage.tokens + (analysis_tokens if n == 1 else 0),
            seconds=round(translation.usage.seconds + run_seconds, 2),
            cost_usd=money(translation.usage.cost_usd + (analysis_cost if n == 1 else Decimal(0))),
            python_code=code if target == 'python' else None,
            java_code=code if target == 'java' else None,
        )
        attempts.append(attempt)
        if on_attempt:
            on_attempt(attempts, comparison)
        if passed:
            break
    assert comparison is not None
    seconds = time.monotonic() - started
    return LoopResult(analysis, attempts, code, comparison, seconds, tokens, cost, run, generated, generated_run, first)


def add_shrunk(
    comparison: Comparison,
    source: str,
    code: str,
    analysis: Analysis,
    settings: Settings,
    target: Target = 'python',
) -> None:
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
        error=ErrorDetail(code='INTERNAL_ERROR', message='The run failed unexpectedly. Try again.', retryable=True)
    )


@dataclass
class Rescue:
    """Who wrote the code when the main Gemini model could not. Both are None on a normal run."""

    cached: CachedResult | None = None
    fallback: Fallback | None = None


def with_rescue(
    source: str,
    modernizer: Modernizer,
    settings: Settings,
    loop: Callable[[Modernizer, int], LoopResult],
    java: bool,
    before: Rescue | None = None,
) -> tuple[LoopResult, Rescue]:
    """Runs the loop. When Gemini (its backup model included) fails, runs it again with the port Gemini made of
    this program before, or else in offline practice mode if this is a bundled sample.

    `before` is what rescued the Python port, so the Java port does not wait for Gemini to fail again.
    """
    answer = load(source, settings)
    has_cached = answer is not None and not (java and answer.java_code is None)
    offline = offline_backup(source)
    try:
        if before and before.cached and has_cached:
            raise AIError(before.cached.code, before.cached.message)  # type: ignore[arg-type]
        if before and before.fallback and before.fallback.kind == 'offline':
            raise AIError(before.fallback.code, before.fallback.message)  # type: ignore[arg-type]
        result = loop(modernizer, settings.max_attempts)
        switched: AIError | None = getattr(modernizer, 'switched', None)
        if switched is None:
            return result, Rescue()
        return result, Rescue(
            fallback=Fallback(
                kind='backup_model', model=modernizer.model_name, code=switched.code, message=switched.message
            )
        )
    except AIError as exc:
        if answer is not None and has_cached:
            log.warning('Gemini failed (%s), using the port cached on %s', exc.code, answer.saved_at)
            cached = CachedResult(model=answer.model, saved_at=answer.saved_at, code=exc.code, message=exc.message)
            return loop(CachedModernizer(answer, exc), 1), Rescue(cached=cached)
        if offline is None or modernizer.model_name == offline.model_name:
            raise
        log.warning('Gemini failed (%s), using offline practice mode', exc.code)
        fallback = Fallback(kind='offline', model=offline.model_name, code=exc.code, message=exc.message)
        return loop(offline, settings.max_attempts), Rescue(fallback=fallback)


def by_gemini(rescue: Rescue) -> bool:
    """Only a port Gemini wrote in this run is saved for later."""
    return rescue.cached is None and (rescue.fallback is None or rescue.fallback.kind == 'backup_model')


def make_plan(source: str, records: list[str], expected: list[str], settings: Settings) -> TestPlan | None:
    """Coverage is extra evidence: when it cannot be measured, the run goes on without it."""
    try:
        plan = build_plan(source, records, settings)
    except Exception as exc:  # noqa: BLE001
        log.warning('No branch coverage for this program: %s', exc)
        return None
    try:
        scan_traps(plan, source, records, expected, settings)
    except Exception as exc:  # noqa: BLE001
        log.warning('The trap scan did not finish: %s', exc)
    return plan


def save_logic(
    files: RunFiles,
    plan: TestPlan | None,
    source: str,
    python: LoopResult,
    tested: list[tuple[str, str]],
    java: PortRun | None = None,
) -> None:
    if plan is None:
        return
    files.save_logic(
        build_report(
            plan,
            python.analysis.rules,
            source,
            python.final_code,
            python.comparison,
            python.generated,
            python.generated_run,
            java,
            python.analysis.traps,
            python.first,
            tested,
        )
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

        plan = make_plan(source, records, expected, settings)
        tests = None
        if plan and plan.records:
            files.save_generated(plan.records)
            tests = GeneratedTests(plan.records, plan.expected, files.generated_path)

        def show_progress(attempts: list[Attempt], comparison: Comparison) -> None:
            def change(job: Job) -> None:
                job.attempts = list(attempts)

            store.update(job_id, change)

        def loop(ai: Modernizer, attempts: int) -> LoopResult:
            return repair_loop(
                source,
                records,
                files.input_path,
                expected,
                ai,
                settings,
                attempts,
                show_progress,
                tests=tests,
                probes=plan.traps if plan else None,
            )

        result, rescue = with_rescue(source, modernizer, settings, loop, java=False)
        if by_gemini(rescue) and result.attempts[-1].status == 'passed':
            save_python(source, modernizer, result.analysis, result.final_code, settings)

        files.save_outputs(build_outputs(records, expected, result.final_run.lines, result.final_run.error))
        save_logic(files, plan, source, result, list(zip(records, expected, strict=True)))

        def finish(job: Job) -> None:
            job.status = 'done'
            job.python_code = result.final_code
            job.rules = [Rule(**vars(r)) for r in result.analysis.rules]
            job.traps = [Trap(**vars(t)) for t in result.analysis.traps]
            job.parity = result.comparison.parity
            job.generated_parity = result.generated.parity if result.generated else None
            job.attempts = result.attempts
            job.cached, job.fallback = rescue.cached, rescue.fallback
            if rescue.cached or rescue.fallback:
                job.model = (rescue.cached or rescue.fallback).model  # type: ignore[union-attr]
            if (
                rescue.cached is None and result.first
            ):  # a cached port is an already repaired one, so it says nothing about the first try
                job.money_impact = money_impact(result.first[0], records)
            if settings.java_target:
                job.java = JavaPort(status='running')

        store.update(job_id, finish)
    except Exception as exc:  # noqa: BLE001 - every failure becomes a failed job
        error = to_error(exc)

        def fail(job: Job) -> None:
            job.status = 'failed'
            job.error = error

        store.update(job_id, fail)
        return
    if settings.java_target:
        port_to_java(job_id, source, records, expected, result, plan, tests, store, modernizer, settings, rescue)


def port_to_java(
    job_id: str,
    source: str,
    records: list[str],
    expected: list[str],
    python: LoopResult,
    plan: TestPlan | None,
    tests: GeneratedTests | None,
    store: JobStore,
    modernizer: Modernizer,
    settings: Settings,
    before: Rescue | None = None,
) -> None:
    """The second target. It runs after the Python result is saved, so a problem here never loses that result."""
    files = run_files(job_id, settings)

    def save(**changes) -> None:
        def change(job: Job) -> None:
            job.java = (job.java or JavaPort(status='running')).model_copy(update=changes)

        store.update(job_id, change)

    def show_progress(attempts: list[Attempt], comparison: Comparison) -> None:
        save(attempts=list(attempts), java_code=attempts[-1].java_code)

    try:
        if not (settings.java and settings.javac):
            raise ApiError('COMPILE_ERROR', 'Java was not made: this server has no JDK 21. Install it and restart.')

        def loop(ai: Modernizer, attempts: int) -> LoopResult:
            return repair_loop(
                source,
                records,
                files.input_path,
                expected,
                ai,
                settings,
                attempts,
                show_progress,
                target='java',
                analysis=python.analysis,
                tests=tests,
                probes=plan.traps if plan else None,
            )

        result, rescue = with_rescue(source, modernizer, settings, loop, java=True, before=before)
        if by_gemini(rescue) and result.attempts[-1].status == 'passed':
            save_java(source, modernizer, result.final_code, settings)
        files.save_outputs(
            build_outputs(records, expected, python.final_run.lines, python.final_run.error, result.final_run)
        )
        save_logic(files, plan, source, python, list(zip(records, expected, strict=True)), result.generated_run)
        save(
            status=result.attempts[-1].status,
            java_code=result.final_code,
            parity=result.comparison.parity,
            generated_parity=result.generated.parity if result.generated else None,
            attempts=result.attempts,
            cached=rescue.cached,
            fallback=rescue.fallback,
        )
    except Exception as exc:  # noqa: BLE001 - shown on the Java panel; the Python result stands
        save(status='error', error=to_error(exc))
