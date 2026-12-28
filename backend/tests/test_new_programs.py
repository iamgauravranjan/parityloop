"""Programs ParityLoop has never seen: not in backend/samples, unknown to the offline fake.

They differ on purpose: record-sequential file, SEARCH over a REDEFINES table, overpunched
signs, free format with EVALUATE ALSO, and a balance carried from record to record.
gemini.json holds the real Gemini replies (tests/programs/record_gemini.py), so the whole
loop is replayed here without a key.
"""

import importlib.util
import json
import random
from types import SimpleNamespace

import pytest

from app.ai.gemini import GeminiModernizer
from app.cobol_source import check_records_fit, read_input_file
from app.config import BACKEND_DIR, settings
from app.parity import compare
from app.pipeline import cobol_outputs, repair_loop
from app.runners.python import run_python
from app.validation import check_cobol, check_records

from .test_api import needs_cobc, upload, wait_for

PROGRAMS = BACKEND_DIR / 'tests' / 'programs'
NAMES = ['goldloan', 'prepay', 'locker', 'sweep']
RECORDED = [n for n in NAMES if (PROGRAMS / n / 'gemini.json').exists()]


def load_maker(path):
    spec = importlib.util.spec_from_file_location(f'make_{path.parent.name}', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load(name):
    folder = PROGRAMS / name
    source = check_cobol('program.cbl', (folder / 'program.cbl').read_bytes(), 1_000_000)
    records = check_records((folder / 'input.txt').read_bytes(), 1_000_000)
    check_records_fit(records, source, read_input_file(source))
    return source, records


def write(tmp_path, records):
    path = tmp_path / 'input.txt'
    path.write_text('\n'.join(records) + '\n', encoding='utf-8', newline='\n')
    return path


def replay(name):
    data = json.loads((PROGRAMS / name / 'gemini.json').read_text(encoding='utf-8'))
    replies = [
        SimpleNamespace(
            text=r['text'],
            usage_metadata=SimpleNamespace(
                prompt_token_count=r['prompt_tokens'],
                candidates_token_count=r['output_tokens'],
                thoughts_token_count=r['thought_tokens'],
                total_token_count=r['prompt_tokens'] + r['output_tokens'] + r['thought_tokens'],
            ),
        )
        for r in data['replies']
    ]
    client = SimpleNamespace(models=SimpleNamespace(generate_content=lambda **_: replies.pop(0)))
    return GeminiModernizer(client=client, model=data['model'], sleep=lambda _s: None)


@needs_cobc
@pytest.mark.parametrize('name', NAMES)
def test_cobol_prints_one_line_per_record(name, tmp_path):
    source, records = load(name)
    lines = cobol_outputs(source, write(tmp_path, records), settings)
    assert len(lines) == len(records)
    assert all('=' in line for line in lines)


@needs_cobc
@pytest.mark.parametrize('name', RECORDED)
def test_recorded_gemini_port_matches_and_survives_new_data(name, tmp_path):
    source, records = load(name)
    path = write(tmp_path, records)
    expected = cobol_outputs(source, path, settings)
    result = repair_loop(source, records, path, expected, replay(name), settings, settings.max_attempts)
    assert result.comparison.parity.matched == len(records)
    assert result.analysis.rules

    # The same port, on input data Gemini and the repair loop never saw.
    maker = getattr(load_maker(PROGRAMS / 'make_inputs.py'), name)
    for seed in (1, 2):
        fresh = maker(random.Random(seed))
        path = write(tmp_path, fresh)
        run = run_python(result.final_code, path, settings)
        assert compare(fresh, cobol_outputs(source, path, settings), run.lines, run.error).parity.failures == []


@needs_cobc
@pytest.mark.parametrize('name', sorted(p.parent.name for p in settings.samples_dir.glob('*/reference.py')))
def test_samples_match_on_different_input_data(name, tmp_path):
    folder = settings.samples_dir / name
    source = (folder / 'program.cbl').read_text(encoding='utf-8')
    reference = (folder / 'reference.py').read_text(encoding='utf-8')
    records = load_maker(settings.samples_dir / 'make_inputs.py').MAKERS[name](random.Random(2026))
    check_records_fit(records, source, read_input_file(source))
    path = write(tmp_path, records)
    run = run_python(reference, path, settings)
    assert compare(records, cobol_outputs(source, path, settings), run.lines, run.error).parity.failures == []


@needs_cobc
def test_offline_fake_refuses_an_unseen_program_clearly():
    folder = PROGRAMS / 'locker'
    created = upload(cobol=(folder / 'program.cbl').read_bytes(), records=(folder / 'input.txt').read_bytes())
    job = wait_for(created.json()['job_id'])
    assert job['status'] == 'failed'
    assert job['error']['error']['code'] == 'GEMINI_UNAVAILABLE'
    assert 'only port the bundled samples' in job['error']['error']['message']
    assert job['error']['error']['retryable'] is False


@needs_cobc
def test_offline_fake_does_not_pass_off_an_edited_sample():
    source = (settings.samples_dir / 'tds' / 'program.cbl').read_bytes().replace(b'MOVE 10 ', b'MOVE 11 ')
    assert source != (settings.samples_dir / 'tds' / 'program.cbl').read_bytes()
    assert wait_for(upload(cobol=source).json()['job_id'])['status'] == 'failed'
