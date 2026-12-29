"""Verify new code: a fresh, recorded run of the COBOL and one port."""

import pytest

from app.config import settings
from app.errors import ApiError
from app.models import JavaPort, Job, Review
from app.verify import verify

MINBAL = settings.samples_dir / 'minbal'
SOURCE = (MINBAL / 'program.cbl').read_text(encoding='utf-8')
RECORDS = (MINBAL / 'input.txt').read_text(encoding='utf-8').splitlines()[:20]
PYTHON = (MINBAL / 'reference.py').read_text(encoding='utf-8')
needs_cobc = pytest.mark.skipif(not settings.cobc, reason='GnuCOBOL (cobc) is not installed')
needs_java = pytest.mark.skipif(not settings.javac, reason='JDK is not installed')


def job(**changes):
    return Job(job_id='j_v', status='done', cobol_source=SOURCE, python_code=PYTHON, **changes)


@needs_cobc
def test_python_is_really_run_and_leaves_nothing_behind():
    result = verify(job(), RECORDS, 'python', None, settings)
    assert (result.matched, result.records, result.error) == (20, 20, None)
    assert [s.label for s in result.steps] == ['Compile the COBOL', 'Run the COBOL', 'Run the Python']
    assert all(s.pid > 0 and s.exit_code == 0 and s.seconds > 0 for s in result.steps)
    assert not any('/' in s.command or '\\' in s.command for s in result.steps)
    again = verify(job(), RECORDS, 'python', None, settings)
    assert again.steps[0].label == 'Compile the COBOL'  # compiled again, not reused
    assert {s.pid for s in again.steps} != {s.pid for s in result.steps}
    assert not list(settings.work_dir.glob('verify-*/input.txt'))


@needs_cobc
def test_changed_code_and_a_crash_are_caught():
    broken = PYTHON.replace('def run(', 'def original(') + (
        '\n\ndef run(records):\n    lines = original(records)\n    lines[7] = "FEE=1"\n    return lines\n'
    )
    result = verify(job(review=Review(state='edited', edited_code=broken)), RECORDS, 'python', None, settings)
    assert result.matched == 19
    assert [r.record for r in result.rows if not r.match] == [8]
    crash = verify(
        job(review=Review(state='edited', edited_code='def run(r):\n    return 1 / 0\n')),
        RECORDS,
        'python',
        None,
        settings,
    )
    assert crash.matched == 0 and 'ZeroDivisionError' in crash.error
    assert crash.steps[-1].exit_code == 3


@needs_cobc
def test_own_record_is_checked_then_run_through_both_programs():
    own = RECORDS[3]
    result = verify(job(), RECORDS, 'python', own, settings)
    last = result.rows[-1]
    assert result.records == 21 and last.own and last.match and last.input == own
    assert last.cobol and last.output
    for bad in (own[:-1], own + 'X', 'é' * len(own), own[:-1] + '\n'):
        with pytest.raises(ApiError) as error:
            verify(job(), RECORDS, 'python', bad, settings)
        assert error.value.code == 'INVALID_INPUT' and 'our record' in error.value.message


@needs_cobc
@needs_java
def test_java_is_compiled_and_run():
    java = (MINBAL / 'reference.java').read_text(encoding='utf-8')
    result = verify(job(java=JavaPort(status='passed', java_code=java)), RECORDS, 'java', None, settings)
    assert [s.label for s in result.steps][2:] == ['Compile the Java', 'Run the Java']
    assert '... Ported input.txt' in result.steps[-1].command
    assert result.steps[-1].exit_code == 0 and (result.matched, result.error) == (20, None)
    bad = verify(job(java=JavaPort(status='failed', java_code='class Ported {')), RECORDS, 'java', None, settings)
    assert bad.matched == 0 and bad.error.startswith('line 1: ') and '\n' not in bad.error


def test_missing_code_is_refused():
    with pytest.raises(ApiError, match='no Java code'):
        verify(job(), RECORDS, 'java', None, settings)


@needs_cobc
def test_a_changed_copy_runs_for_this_check_only():
    mine = job()
    broken = 'def run(records):\n    return []\n'
    result = verify(mine, RECORDS, 'python', None, settings, broken)
    assert result.changed and result.matched == 0
    assert mine.python_code == PYTHON
    after = verify(mine, RECORDS, 'python', None, settings)
    assert not after.changed and after.matched == 20
    assert after.code_sha256 != result.code_sha256
