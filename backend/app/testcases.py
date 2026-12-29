"""Test cases with known answers, run on the COBOL and both ports like an online judge.

The expected answers live in samples/<name>/cases.json. They were worked out from the bank rules, not copied
from a program's output, so the COBOL is being tested here too.
"""

from __future__ import annotations

import json
import tempfile
from dataclasses import replace
from datetime import UTC, datetime
from functools import cache
from pathlib import Path
from typing import Literal

from .cobol_source import program_code
from .config import Settings
from .errors import ApiError
from .models import CaseOutput, Job, OwnCase, ProgramScore, TestCase, TestCaseList, TestReport, TestResult
from .parity import parse_line, same_value
from .runners.cobol import CobolProgram
from .runners.port import PortRun
from .runners.process import record_steps
from .verify import check_own_record, new_code, run_fresh_port, slots

Program = Literal['cobol', 'python', 'java']


@cache
def _prepared(samples_dir: Path) -> dict[str, list[TestCase]]:
    return {
        program_code((path.parent / 'program.cbl').read_text(encoding='utf-8')): [
            TestCase(**case) for case in json.loads(path.read_text(encoding='utf-8'))
        ]
        for path in sorted(samples_dir.glob('*/cases.json'))
    }


def list_cases(job: Job, records: list[str], expected: list[str], settings: Settings) -> TestCaseList:
    """Prepared cases exist only for the bundled programs; any program can take a person's own case."""
    return TestCaseList(
        cases=_prepared(settings.samples_dir).get(program_code(job.cobol_source or ''), []),
        fields=[name for name in parse_line(expected[0]) if name != '_'] if expected else [],
        sample_record=records[0] if records else None,
    )


def _own_case(own: OwnCase, listed: TestCaseList, source: str) -> TestCase:
    if not listed.sample_record:
        raise ApiError('INVALID_INPUT', 'The test inputs for this run are no longer on the server.')
    check_own_record(own.input, len(listed.sample_record), source)
    expected = {name: value.strip() for name, value in own.expected.items() if value.strip()}
    if not expected:
        raise ApiError('INVALID_INPUT', 'Type at least one expected answer for your test case.')
    if unknown := [name for name in expected if name not in listed.fields]:
        raise ApiError('INVALID_INPUT', f'This program does not print {unknown[0]}.')
    return TestCase(name='Your test case', why='', input=own.input, expected=expected, own=True)


def _judge(case: TestCase, line: str | None, complete: bool) -> CaseOutput:
    """`complete`: every printed field must have an expected answer. A person may fill in only some of them."""
    if line is None:
        return CaseOutput(output=None, passed=False, wrong_fields=[])
    got = parse_line(line)
    names = dict.fromkeys([*case.expected, *(got if complete else [])])
    wrong = [n for n in names if n not in got or n not in case.expected or not same_value(case.expected[n], got[n])]
    return CaseOutput(output=line, passed=not wrong, wrong_fields=wrong)


def run_cases(job: Job, records: list[str], expected: list[str], own: OwnCase | None, settings: Settings) -> TestReport:
    source = job.cobol_source or ''
    listed = list_cases(job, records, expected, settings)
    cases = [*listed.cases, *([_own_case(own, listed, source)] if own else [])]
    if not cases:
        raise ApiError('INVALID_INPUT', 'This program has no prepared test cases. Add your own case first.')

    ran_at = datetime.now(UTC).isoformat(timespec='seconds').replace('+00:00', 'Z')
    runs: dict[Program, PortRun] = {}
    with (
        slots,
        record_steps() as steps,
        tempfile.TemporaryDirectory(dir=settings.work_dir, prefix='verify-', ignore_cleanup_errors=True) as tmp,
    ):
        fresh = replace(settings, work_dir=Path(tmp))
        input_path = Path(tmp) / 'input.txt'
        input_path.write_text('\n'.join(c.input for c in cases) + '\n', encoding='utf-8', newline='\n')
        runs['cobol'] = PortRun(CobolProgram(source, fresh).run(input_path), None)
        for target in ('python', 'java'):
            try:
                code = new_code(job, target)
            except ApiError:
                continue  # this run has no code in that language
            runs[target] = run_fresh_port(code, input_path, fresh, target)

    results = [
        TestResult(
            case=case,
            outputs={
                name: _judge(case, run.lines[i] if not run.error and i < len(run.lines) else None, not case.own)
                for name, run in runs.items()
            },
        )
        for i, case in enumerate(cases)
    ]
    return TestReport(
        ran_at=ran_at,
        programs=[
            ProgramScore(
                program=name, passed=sum(r.outputs[name].passed for r in results), total=len(cases), error=run.error
            )
            for name, run in runs.items()
        ],
        results=results,
        steps=steps,
    )
