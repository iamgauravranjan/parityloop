"""Java runner, emi reference, compile-error and timeout tests."""

import shutil

import pytest

from app.config import settings
from app.errors import ApiError
from app.pipeline import cobol_outputs
from app.runners.java import run_java
from app.ai.fake import FakeModernizer
from app.parity import compare
from app.shrink import shrink_failures
from app.pipeline import repair_loop
from app import pipeline


needs_java = pytest.mark.skipif(
    not shutil.which('javac') or not shutil.which('java'),
    reason='javac and java are required',
)


@needs_java
@pytest.mark.skipif(not settings.cobc, reason='GnuCOBOL (cobc) is not installed')
def test_emi_java_reference_matches_cobol(tmp_path):
    folder = settings.samples_dir / 'emi'
    code = (folder / 'reference.java').read_text(encoding='utf-8')
    run = run_java(code, folder / 'input.txt', settings)
    records = (folder / 'input.txt').read_text(encoding='utf-8').splitlines()
    expected = cobol_outputs((folder / 'program.cbl').read_text(encoding='utf-8'),
                             folder / 'input.txt', settings)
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
@pytest.mark.skipif(not settings.cobc, reason='GnuCOBOL (cobc) is not installed')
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
@pytest.mark.skipif(not settings.cobc, reason='GnuCOBOL (cobc) is not installed')
def test_fake_modernizer_java_translate_fail_repair_pass(monkeypatch):
    folder = settings.samples_dir / 'emi'
    source = (folder / 'program.cbl').read_text(encoding='utf-8')
    input_path = folder / 'input.txt'
    records = input_path.read_text(encoding='utf-8').splitlines()
    expected = cobol_outputs(source, input_path, settings)

    def forbidden_python(*args, **kwargs):
        raise AssertionError('Java repair loop called run_python')

    monkeypatch.setattr(pipeline, 'run_python', forbidden_python)
    result = repair_loop(
        source, records, input_path, expected, FakeModernizer(), settings, 3, target='java'
    )
    assert result.comparison.passed
    assert len(result.attempts) >= 2
