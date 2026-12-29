"""Test cases with known answers: the COBOL and both ports must give them."""

import json

import pytest

from app.config import settings
from app.errors import ApiError
from app.models import JavaPort, Job, OwnCase
from app.testcases import list_cases, run_cases

NAMES = sorted(p.parent.name for p in settings.samples_dir.glob('*/cases.json'))
needs_tools = pytest.mark.skipif(not (settings.cobc and settings.javac), reason='GnuCOBOL and a JDK are needed')


def load(name, python=None, java=True):
    folder = settings.samples_dir / name
    read = lambda file: (folder / file).read_text(encoding='utf-8')  # noqa: E731
    job = Job(
        job_id='j_t',
        status='done',
        cobol_source=read('program.cbl'),
        python_code=python or read('reference.py'),
        java=JavaPort(status='passed', java_code=read('reference.java')) if java else None,
    )
    return job, read('input.txt').splitlines()


def expected_line(name):
    case = json.loads((settings.samples_dir / name / 'cases.json').read_text(encoding='utf-8'))[0]
    return [';'.join(f'{k}={v}' for k, v in case['expected'].items())]


def test_every_sample_has_cases():
    assert NAMES == sorted(p.parent.name for p in settings.samples_dir.glob('*/program.cbl'))


@needs_tools
@pytest.mark.parametrize('name', NAMES)
def test_all_three_programs_give_the_known_answers(name):
    job, records = load(name)
    report = run_cases(job, records, expected_line(name), None, settings)
    assert [p.program for p in report.programs] == ['cobol', 'python', 'java']
    for program in report.programs:
        assert (program.passed, program.error) == (program.total, None), program
        assert program.total == len(report.results) >= 6
    assert len(report.steps) == 5


@needs_tools
def test_own_case_checks_only_the_answers_given():
    job, records = load('ccdue', java=False)
    line = expected_line('ccdue')
    record = 'T999999+000512300000010000045'
    good = run_cases(job, records, line, OwnCase(input=record, expected={'LATE-FEE': '750', 'GST': ' '}), settings)
    assert [(p.program, p.passed, p.total) for p in good.programs] == [('cobol', 14, 14), ('python', 14, 14)]
    assert good.results[-1].case.own
    bad = run_cases(job, records, line, OwnCase(input=record, expected={'LATE-FEE': '751'}), settings)
    assert all(o.wrong_fields == ['LATE-FEE'] and not o.passed for o in bad.results[-1].outputs.values())


@needs_tools
def test_wrong_and_crashing_code_fail_the_cases():
    job, records = load('minbal')
    job.python_code = job.python_code.replace('5000', '5001')
    wrong = {p.program: p for p in run_cases(job, records, expected_line('minbal'), None, settings).programs}
    assert wrong['python'].passed < wrong['python'].total and wrong['java'].passed == wrong['java'].total
    job.python_code = 'def run(records):\n    return 1 / 0\n'
    crash = {p.program: p for p in run_cases(job, records, expected_line('minbal'), None, settings).programs}
    assert crash['python'].passed == 0 and 'ZeroDivisionError' in crash['python'].error


def test_other_programs_have_no_prepared_cases_and_bad_own_cases_are_refused():
    job, records = load('ccdue')
    line = expected_line('ccdue')
    for own in (
        OwnCase(input='123', expected={'GST': '1'}),
        OwnCase(input=records[0], expected={}),
        OwnCase(input=records[0], expected={'NOPE': '1'}),
    ):
        with pytest.raises(ApiError) as error:
            run_cases(job, records, line, own, settings)
        assert error.value.code == 'INVALID_INPUT'
    job.cobol_source = job.cobol_source.replace('1100', '1101')
    assert list_cases(job, records, line, settings).cases == []
    with pytest.raises(ApiError, match='Add your own case'):
        run_cases(job, records, line, None, settings)
