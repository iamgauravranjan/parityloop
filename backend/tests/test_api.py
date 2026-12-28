"""End-to-end API tests with the offline fake AI and the real GnuCOBOL compiler."""

import json
import time

import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.main import app

ME = {'X-User-Name': 'Asha', 'X-User-Role': 'developer'}
client = TestClient(app, headers=ME)
SAMPLE = settings.samples_dir / 'tds'
needs_cobc = pytest.mark.skipif(not settings.cobc, reason='GnuCOBOL (cobc) is not installed')


def upload(cobol_name='tds.cbl', cobol=None, records=None):
    files = {
        'cobol_file': (cobol_name, cobol if cobol is not None else (SAMPLE / 'program.cbl').read_bytes()),
        'input_file': ('input.txt', records if records is not None else (SAMPLE / 'input.txt').read_bytes()),
    }
    return client.post('/api/v1/jobs', files=files)


def wait_for(job_id, timeout=90):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        job = client.get(f'/api/v1/jobs/{job_id}').json()
        if job['status'] in ('done', 'failed'):
            return job
        time.sleep(0.3)
    raise AssertionError('job did not finish')


def assert_error(response, status, code):
    assert response.status_code == status
    body = response.json()
    assert set(body['error']) == {'code', 'message', 'retryable'}
    assert body['error']['code'] == code


@needs_cobc
def test_job_repairs_until_outputs_match_then_review():
    created = upload()
    assert created.status_code == 202
    assert created.json()['status'] == 'queued'
    job = wait_for(created.json()['job_id'])

    assert job['status'] == 'done', job.get('error')
    assert job['parity'] == {'records': 200, 'matched': 200, 'failures': []}
    assert [a['status'] for a in job['attempts']] == ['failed', 'passed']
    assert all(isinstance(a['cost_usd'], str) for a in job['attempts'])
    assert job['review'] == {'state': 'pending'}
    assert any(t['type'] == 'ROUNDED' for t in job['traps'])
    assert 'def run' in job['python_code']

    review = f'/api/v1/jobs/{job["job_id"]}/review'
    broken = client.post(review, json={'decision': 'edit', 'edited_code': 'def run(records):\n    return []\n'})
    assert_error(broken, 400, 'INVALID_INPUT')
    assert 'different outputs on 200 of 200' in broken.json()['error']['message']
    wrong = job['attempts'][0]['python_code']  # attempt 1 truncated instead of rounding
    assert_error(client.post(review, json={'decision': 'edit', 'edited_code': wrong}), 400, 'INVALID_INPUT')
    assert client.get(f'/api/v1/jobs/{job["job_id"]}').json()['review'] == {'state': 'pending'}

    good = job['python_code'] + '\n# reviewed by a human\n'
    edited = client.post(review, json={'decision': 'edit', 'edited_code': good})
    assert edited.status_code == 200
    saved = edited.json()['review']
    assert saved.pop('decided_at').endswith('Z')
    assert saved == {'state': 'edited', 'edited_code': good, 'decided_by': 'Asha'}
    rejected = client.post(f'/api/v1/jobs/{job["job_id"]}/review', json={'decision': 'reject'})
    assert rejected.json()['review']['state'] == 'rejected'


@needs_cobc
def test_compile_error_fails_the_job():
    bad = (SAMPLE / 'program.cbl').read_bytes().replace(b'CLOSE IN-FILE', b'CLOSE NO-SUCH')
    job = wait_for(upload(cobol=bad).json()['job_id'])
    assert job['status'] == 'failed'
    assert job['error']['error']['code'] == 'COMPILE_ERROR'


def test_upload_errors():
    assert_error(upload(records=b'AAA\nBB\n'), 400, 'INVALID_INPUT')
    assert_error(upload(cobol_name='notes.txt'), 400, 'INVALID_INPUT')
    missing = client.post('/api/v1/jobs', files={'cobol_file': ('a.cbl', b'x')})
    assert_error(missing, 400, 'INVALID_INPUT')


def test_unknown_job_and_bad_review():
    assert_error(client.get('/api/v1/jobs/j_nope'), 404, 'NOT_FOUND')
    assert_error(client.post('/api/v1/jobs/j_nope/review', json={'decision': 'accept'}), 404, 'NOT_FOUND')


def test_latest_evaluation_shape():
    body = client.get('/api/v1/evaluations/latest').json()
    assert isinstance(body['runs'], list)


def test_published_evaluation_is_the_fallback(tmp_path):
    from app.evaluation import load_latest, main

    published = tmp_path / 'published.json'
    published.write_text(
        '{"runs": [{"name": "ParityLoop", "parity_percent": "100.0", "failing_cases": 0, '
        '"seconds": 1.0, "tokens": 1, "cost_usd": "0.0001"}]}',
        encoding='utf-8',
    )
    empty = type(settings)(**{**vars(settings), 'work_dir': tmp_path / 'none'})
    assert load_latest(empty, published).runs[0].name == 'ParityLoop'
    assert load_latest(empty, tmp_path / 'missing.json').runs == []
    assert main(['--publish']) == 2  # tests run with the offline fake


@needs_cobc
def test_evaluation_waits_out_rate_limits(tmp_path):
    from app.ai.fake import FakeModernizer
    from app.ai.interface import AIError
    from app.evaluation import evaluate

    class Limited(FakeModernizer):
        calls = 0

        def one_shot(self, cobol_source):
            Limited.calls += 1
            if Limited.calls == 1:
                raise AIError('GEMINI_RATE_LIMIT', 'quota')
            return super().one_shot(cobol_source)

    waits = []
    cfg = type(settings)(**{**vars(settings), 'work_dir': tmp_path})
    result = evaluate(Limited(), cfg, sleep=waits.append)
    assert waits == [65.0]
    assert result.runs[1].parity_percent == '100.0'


@needs_cobc
def test_evaluation_resumes_after_the_daily_quota(tmp_path):
    from app.ai.fake import FakeModernizer
    from app.ai.interface import AIError
    from app.evaluation import QuotaUsedUp, detail_path, evaluate, progress_path

    class DailyCap(FakeModernizer):
        calls = 0
        cap = 2  # one-shot calls allowed before the "day" runs out

        def one_shot(self, cobol_source):
            DailyCap.calls += 1
            if DailyCap.calls > DailyCap.cap:
                raise AIError('GEMINI_RATE_LIMIT', 'daily quota used up', retryable=False)
            return super().one_shot(cobol_source)

    cfg = type(settings)(**{**vars(settings), 'work_dir': tmp_path})
    total = len([p for p in settings.samples_dir.iterdir() if (p / 'program.cbl').exists()])
    with pytest.raises(QuotaUsedUp) as stopped:
        evaluate(DailyCap(), cfg, sleep=lambda _: None)
    assert (stopped.value.done, stopped.value.total) == (2, total)
    assert progress_path(cfg).exists()

    DailyCap.cap = 99  # the next day
    calls_before = DailyCap.calls
    result = evaluate(DailyCap(), cfg, sleep=lambda _: None)
    assert DailyCap.calls - calls_before == total - 2  # the 2 saved programs are not run again
    assert result.runs[1].parity_percent == '100.0'
    assert not progress_path(cfg).exists()
    assert len(json.loads(detail_path(cfg).read_text(encoding='utf-8'))['programs']) == total


def test_health_names_the_active_ai(monkeypatch):
    assert client.get('/api/v1/health').json()['ai_mode'] == 'offline_fake'
    monkeypatch.setenv('PARITYLOOP_AI', 'gemini')
    monkeypatch.setenv('GEMINI_API_KEY', '')
    assert client.get('/api/v1/health').json()['ai_mode'] == 'unavailable'
    monkeypatch.setenv('GEMINI_API_KEY', 'not-a-real-key')
    monkeypatch.setenv('GEMINI_MODEL', 'gemini-3.8-flash')
    body = client.get('/api/v1/health').json()
    assert (body['ai_mode'], body['ai']) == ('gemini', 'gemini-3.8-flash')


def test_upload_refuses_input_for_another_program():
    other = (settings.samples_dir / 'emi' / 'input.txt').read_bytes()
    wrong_width = upload(records=(settings.samples_dir / 'atm' / 'input.txt').read_bytes())
    assert_error(wrong_width, 400, 'INVALID_INPUT')
    assert '23-character records' in wrong_width.json()['error']['message']
    wrong_data = upload(records=other.replace(b'0', b'?'))
    assert_error(wrong_data, 400, 'INVALID_INPUT')


def test_unexpected_errors_keep_the_error_shape(monkeypatch):
    def broken():
        raise RuntimeError('boom')

    monkeypatch.setattr('app.main.active_ai', broken)
    quiet = TestClient(app, raise_server_exceptions=False, headers=ME)
    assert_error(quiet.get('/api/v1/health'), 500, 'INTERNAL_ERROR')


@needs_cobc
def test_python_errors_say_where():
    from app.runners.python import run_python

    code = 'def run(records):\n    x = {}\n    return [x["missing"] for r in records]\n'
    run = run_python(code, SAMPLE / 'input.txt', settings)
    assert run.error is not None
    assert run.error.startswith("KeyError: 'missing' (line 3")
