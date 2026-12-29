"""Money impact, the verification report, and the cached port used when Gemini fails."""

import hashlib
from dataclasses import replace

import pytest

from app import cache
from app.ai.fake import FakeModernizer
from app.ai.interface import AIError
from app.config import settings
from app.money import money_impact
from app.parity import compare
from app.pipeline import run_job
from app.report import build_report, render_html
from app.store import JobStore

from .test_api import SAMPLE, assert_error, client, needs_cobc, upload, wait_for


def impact(expected, got, error=None):
    records = [f'r{n}' for n in range(len(expected))]
    return money_impact(compare(records, expected, got, error), records)


def test_money_impact_counts_each_record_once_and_exactly():
    result = impact(
        ['ID=A;INTEREST=0.10;NET=100.10', 'ID=B;INTEREST=5.00;NET=9.00', 'ID=C;INTEREST=1.00;NET=2.00'],
        ['ID=A;INTEREST=0.20;NET=100.40', 'ID=B;INTEREST=4.80;NET=9.00', 'ID=C;INTEREST=1.00;NET=2.00'],
    )
    assert (result.wrong_records, result.total) == (2, '0.50')  # 0.30 (NET, not 0.10 + 0.30) + 0.20
    assert (result.largest.record, result.largest.field, result.largest.difference) == (1, 'NET', '0.30')
    assert {f.field: (f.records, f.total) for f in result.fields} == {'INTEREST': (2, '0.30'), 'NET': (1, '0.30')}


def test_money_impact_without_amounts():
    crashed = impact(['NET=1.00', 'NET=2.00'], [], 'ZeroDivisionError')
    assert (crashed.wrong_records, crashed.total, crashed.unreadable_records) == (2, '0.00', 2)
    months = impact(['MONTHS=3;STATUS=OK'], ['MONTHS=4;STATUS=OK'])
    assert (months.total, months.unreadable_records, months.fields) == ('0.00', 1, [])
    right = impact(['NET=1.00'], ['NET=1.0'])
    assert (right.wrong_records, right.total, right.largest) == (0, '0.00', None)


@needs_cobc
def test_report_has_everything_the_reviewer_needs():
    job = wait_for(upload().json()['job_id'])
    assert job['money_impact']['wrong_records'] > 0
    url = f'/api/v1/jobs/{job["job_id"]}'
    client.post(f'{url}/review', json={'decision': 'accept'})

    response = client.get(f'{url}/report.json')
    assert 'attachment' in response.headers['content-disposition']
    report = response.json()
    assert report['statement'] == 'Verified on 200 test inputs; not a proof of equivalence.'
    assert report['program']['sha256'] == hashlib.sha256((SAMPLE / 'program.cbl').read_bytes()).hexdigest()
    assert report['input']['file'] == 'input.txt'
    assert report['reviewer']['decision'] == 'accepted'
    assert report['reviewer']['decided_at'].endswith('Z')
    assert len(report['records']) == 200
    assert report['records'][0]['cobol'] and report['records'][0]['python']
    assert report['logic']['traps'] and report['logic']['branches']
    assert [a['status'] for a in report['attempts']['python']] == ['failed', 'passed']
    assert report['cached'] is None

    page = client.get(f'{url}/report.html')
    assert page.headers['content-type'].startswith('text/html')
    for text in ('not a proof of equivalence', report['program']['sha256'], 'accepted', 'branches exercised'):
        assert text in page.text


def test_report_errors_and_escaping():
    assert_error(client.get('/api/v1/jobs/j_nope/report.json'), 404, 'NOT_FOUND')
    store = JobStore()
    job = store.create('x')
    job.python_code = '<script>alert(1)</script>'
    page = render_html(build_report(job, None, None))
    assert '<script>' not in page
    assert '&lt;script&gt;' in page
    assert 'Nothing was verified' in page


class Gemini(FakeModernizer):
    """The offline fake's answers, but treated as real ones; `down` makes every call fail."""

    model_name = 'gemini-test'
    cacheable = True
    down = False
    calls = 0

    def analyze(self, source):
        self.calls += 1
        if self.down:
            raise AIError('GEMINI_UNAVAILABLE', 'Gemini is overloaded.')
        return super().analyze(source)

    def translate_java(self, source, analysis):
        self.calls += 1
        if self.down:
            raise AIError('GEMINI_UNAVAILABLE', 'Gemini is overloaded.')
        return super().translate_java(source, analysis)


@pytest.fixture
def run(tmp_path):
    config = replace(settings, work_dir=tmp_path)
    store = JobStore()
    source = (SAMPLE / 'program.cbl').read_text(encoding='utf-8')
    records = (SAMPLE / 'input.txt').read_text(encoding='utf-8').splitlines()

    def go(modernizer, count=200):
        job = store.create(source)
        run_job(job.job_id, records[-count:], store, modernizer, config)
        return store.get(job.job_id)

    go.source, go.config = source, config
    return go


@needs_cobc
def test_cached_port_is_used_and_checked_again_when_gemini_fails(run, monkeypatch):
    monkeypatch.setenv('PARITYLOOP_AI', 'gemini')  # no offline backup
    failing = Gemini()
    failing.down = True
    failed = run(failing)
    assert (failed.status, failed.error.error.code) == ('failed', 'GEMINI_UNAVAILABLE')

    live = run(Gemini())
    assert live.cached is None and live.money_impact is not None

    failing.calls = 0
    job = run(failing, count=30)  # other inputs than the saved port was made with
    assert job.status == 'done'
    assert (job.cached.code, job.cached.message, job.model) == (
        'GEMINI_UNAVAILABLE',
        'Gemini is overloaded.',
        'gemini-test',
    )
    assert (job.parity.records, job.parity.matched) == (30, 30)
    assert len(job.attempts) == 1 and job.attempts[0].tokens == 0
    assert job.money_impact is None
    assert 'CACHED' in render_html(build_report(job, None, None))
    if job.java.status != 'error':  # needs a JDK
        assert job.java.status == 'passed' and job.java.cached is not None
        assert failing.calls == 1  # Java did not wait for Gemini to fail again


@needs_cobc
def test_a_sample_switches_to_offline_mode_when_gemini_and_the_cache_fail(run):
    failing = Gemini()
    failing.down = True
    job = run(failing, count=30)
    assert job.status == 'done' and job.cached is None
    assert (job.fallback.kind, job.fallback.message) == ('offline', 'Gemini is overloaded.')
    assert job.model == FakeModernizer.model_name
    assert job.parity.matched == 30
    assert cache.load(run.source, run.config) is None  # never saved as a Gemini answer
    assert 'OFFLINE PRACTICE MODE, not Gemini' in render_html(build_report(job, None, None))
    if job.java.status != 'error':  # needs a JDK
        assert job.java.fallback.kind == 'offline' and job.java.parity.matched == 30
        assert failing.calls == 1  # Java did not wait for Gemini to fail again


@needs_cobc
def test_only_java_switches_when_gemini_runs_out_halfway(run):
    class RunsOut(Gemini):
        def translate_java(self, source, analysis):
            raise AIError('GEMINI_RATE_LIMIT', 'Quota used up.', retryable=False)

    job = run(RunsOut(), count=20)
    assert job.fallback is None and job.model == 'gemini-test'
    if job.java.status != 'error':
        assert job.java.fallback.kind == 'offline'


@needs_cobc
def test_a_backup_gemini_model_is_named_and_its_port_is_kept(run):
    ai = Gemini()
    ai.model_name, ai.switched = 'gemini-backup', AIError('GEMINI_RATE_LIMIT', 'Quota used up.')
    job = run(ai, count=20)
    assert (job.fallback.kind, job.fallback.model, job.model) == ('backup_model', 'gemini-backup', 'gemini-backup')
    assert cache.load(run.source, run.config).model == 'gemini-backup'


@needs_cobc
def test_a_cached_port_that_no_longer_matches_is_reported_as_failed(run):
    run(Gemini())
    answer = cache.load(run.source, run.config)
    answer.python_code = 'def run(records):\n    return ["X=1"] * len(records)\n'
    cache._write(run.source, answer, run.config)
    failing = Gemini()
    failing.down = True
    job = run(failing, count=10)
    assert job.cached and job.attempts[-1].status == 'failed'
    assert job.parity.matched == 0


@needs_cobc
def test_offline_fake_answers_are_never_cached(run):
    assert run(FakeModernizer(), count=20).status == 'done'
    assert cache.load(run.source, run.config) is None


@needs_cobc
def test_no_ai_configured_fails_the_run_with_a_reason(monkeypatch):
    monkeypatch.setenv('PARITYLOOP_AI', 'gemini')
    monkeypatch.delenv('GEMINI_API_KEY', raising=False)
    created = upload()
    assert created.status_code == 202
    job = wait_for(created.json()['job_id'])
    assert job['error']['error']['message'] == 'No Gemini API key is set on the server.'
