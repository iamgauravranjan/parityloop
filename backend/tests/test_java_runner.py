"""Java runner, emi reference, compile-error and timeout tests."""

import time

import pytest

from app.ai.fake import FakeModernizer
from app.ai.interface import Translation
from app.config import settings
from app.errors import ApiError
from app.models import JavaPort
from app.parity import compare
from app.pipeline import cobol_outputs, repair_loop
from app.runners import port
from app.runners.java import run_java
from app.shrink import shrink_failures
from app.store import JobStore

from .test_api import client, needs_cobc, upload

needs_java = pytest.mark.skipif(
    not (settings.java and settings.javac),
    reason='javac and java are required',
)


@needs_java
@needs_cobc
@pytest.mark.parametrize('name', sorted(p.parent.name for p in settings.samples_dir.glob('*/program.cbl')))
def test_java_references_match_cobol(name):
    folder = settings.samples_dir / name
    code = (folder / 'reference.java').read_text(encoding='utf-8')
    run = run_java(code, folder / 'input.txt', settings)
    records = (folder / 'input.txt').read_text(encoding='utf-8').splitlines()
    expected = cobol_outputs((folder / 'program.cbl').read_text(encoding='utf-8'), folder / 'input.txt', settings)
    assert run.error is None
    assert run.lines == expected
    assert len(run.lines) == len(records)


@needs_java
def test_java_compile_error_is_reported(tmp_path):
    code = 'public class Ported { public static void main(String[] args) { this is not Java; } }'
    with pytest.raises(ApiError) as exc:
        run_java(code, tmp_path / 'input.txt', settings)
    assert exc.value.code == 'COMPILE_ERROR'
    assert 'Java compile error' in exc.value.message


@needs_java
def test_java_timeout(tmp_path):
    input_path = tmp_path / 'input.txt'
    input_path.write_text('', encoding='utf-8')
    code = """
public class Ported {
    public static void main(String[] args) throws Exception {
        Thread.sleep(30_000);
    }
}
""".strip()
    old = settings.run_timeout
    object.__setattr__(settings, 'run_timeout', 0.1)
    try:
        run = run_java(code, input_path, settings)
    finally:
        object.__setattr__(settings, 'run_timeout', old)
    assert run.error is not None
    assert 'Java port took longer' in run.error


@needs_java
@needs_cobc
def test_java_shrinker_still_finds_failure(tmp_path):
    folder = settings.samples_dir / 'emi'
    source = (folder / 'program.cbl').read_text(encoding='utf-8')
    code = (folder / 'reference.java').read_text(encoding='utf-8')
    wrong = code.replace('2, true, 7, false', '2, false, 7, false')
    records = (folder / 'input.txt').read_text(encoding='utf-8').splitlines()
    expected = cobol_outputs(source, folder / 'input.txt', settings)
    run = run_java(wrong, folder / 'input.txt', settings)
    comparison = compare(records, expected, run.lines, run.error)
    assert not comparison.passed
    layout = FakeModernizer().analyze(source).input_layout
    shrunk = shrink_failures(source, wrong, layout, comparison.mismatches, settings, target='java')
    assert shrunk


@needs_java
@needs_cobc
def test_fake_modernizer_java_translate_fail_repair_pass(monkeypatch):
    folder = settings.samples_dir / 'emi'
    source = (folder / 'program.cbl').read_text(encoding='utf-8')
    input_path = folder / 'input.txt'
    records = input_path.read_text(encoding='utf-8').splitlines()
    expected = cobol_outputs(source, input_path, settings)

    def forbidden_python(*args, **kwargs):
        raise AssertionError('Java repair loop called run_python')

    monkeypatch.setattr(port, 'run_python', forbidden_python)
    result = repair_loop(source, records, input_path, expected, FakeModernizer(), settings, 3, target='java')
    assert result.comparison.passed
    assert len(result.attempts) >= 2


@needs_java
@needs_cobc
def test_java_that_does_not_compile_is_repaired():
    folder = settings.samples_dir / 'tds'
    source = (folder / 'program.cbl').read_text(encoding='utf-8')
    input_path = folder / 'input.txt'
    records = input_path.read_text(encoding='utf-8').splitlines()
    seen: list[str | None] = []

    class Broken(FakeModernizer):
        def translate_java(self, cobol_source, analysis):
            return Translation('', java_code='public class Ported { oops }')

        def repair_java(self, cobol_source, analysis, previous_code, mismatches, compile_error=None):
            seen.append(compile_error)
            return super().repair_java(cobol_source, analysis, previous_code, mismatches, compile_error)

    expected = cobol_outputs(source, input_path, settings)
    result = repair_loop(source, records, input_path, expected, Broken(), settings, 3, target='java')
    assert [a.status for a in result.attempts] == ['failed', 'passed']
    assert 'Java compile error' in (seen[0] or '')
    assert result.attempts[0].java_code and result.attempts[0].python_code is None


def wait_for_java(job_id):
    for _ in range(300):
        job = client.get(f'/api/v1/jobs/{job_id}').json()
        if job['status'] == 'failed' or job.get('java', {}).get('status', 'running') != 'running':
            return job
        time.sleep(0.2)
    raise AssertionError('the Java port did not finish')


@needs_java
@needs_cobc
def test_run_reports_java_code_and_outputs():
    job = wait_for_java(upload().json()['job_id'])
    java = job['java']
    assert java['status'] == 'passed' and 'class Ported' in java['java_code']
    assert java['parity']['matched'] == job['parity']['records']
    assert [a['status'] for a in java['attempts']] == ['failed', 'passed']
    body = client.get(f'/api/v1/jobs/{job["job_id"]}/outputs').json()
    assert body['java_matched'] == body['records'] and body['java_error'] is None
    assert all(r['java'] and r['java_match'] and r['java_diff_fields'] == [] for r in body['rows'])


@needs_cobc
def test_missing_jdk_keeps_the_python_result():
    old = settings.javac
    object.__setattr__(settings, 'javac', None)
    try:
        job = wait_for_java(upload().json()['job_id'])
    finally:
        object.__setattr__(settings, 'javac', old)
    assert job['status'] == 'done' and job['parity']['matched'] == job['parity']['records']
    assert job['java']['status'] == 'error' and 'JDK 21' in job['java']['error']['error']['message']
    assert client.get(f'/api/v1/jobs/{job["job_id"]}/outputs').json()['java_matched'] is None


def test_java_port_interrupted_by_a_restart(tmp_path):
    store = JobStore(tmp_path / 'jobs.json')
    job = store.create('source')

    def python_done(j):
        j.status = 'done'
        j.java = JavaPort(status='running')

    store.update(job.job_id, python_done)
    assert store.active_count() == 1
    again = JobStore(tmp_path / 'jobs.json').get(job.job_id)
    assert again.status == 'done' and again.java.status == 'error'
