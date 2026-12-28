"""The runs list behind the Developer and Admin views."""

from fastapi.testclient import TestClient

from app import main
from app.models import ApiErrorBody, Attempt, ErrorDetail, JavaPort, Parity
from app.report import build_report
from app.store import JobStore

COBOL = '       IDENTIFICATION DIVISION.\n       PROGRAM-ID. CHEQUE.\n'


def attempt(n, status, cost):
    return Attempt(n=n, status=status, tokens=10, seconds=0.1, cost_usd=cost, python_code='secret code')


def finished(job):
    job.status = 'done'
    job.model = 'gemini-3.8-flash'
    job.python_code = 'secret code'
    job.parity = Parity(records=150, matched=150, failures=[])
    job.generated_parity = Parity(records=4, matched=3, failures=[])
    job.attempts = [attempt(1, 'failed', '0.0010'), attempt(2, 'passed', '0.0020')]
    job.java = JavaPort(status='passed', attempts=[attempt(1, 'passed', '0.0004')])


def listing(client, **params):
    return client.get('/api/v1/jobs', params=params).json()['jobs']


def test_developer_sees_own_runs_and_admin_sees_all(tmp_path, monkeypatch):
    store = JobStore(tmp_path / 'jobs.json')
    monkeypatch.setattr(main, 'store', store)
    client = TestClient(main.app)
    first = store.create(COBOL, created_by='Asha').job_id
    second = store.create(COBOL, created_by='Ravi').job_id
    old = store.create('no program id').job_id
    store.update(first, finished)
    store.update(
        second,
        lambda j: (
            setattr(j, 'status', 'failed'),
            setattr(
                j, 'error', ApiErrorBody(error=ErrorDetail(code='TIMEOUT', message='Took too long.', retryable=True))
            ),
        ),
    )

    assert [j['job_id'] for j in listing(client)] == [old, second, first]  # newest first
    assert [j['job_id'] for j in listing(client, created_by=' asha ')] == [first]
    assert listing(client, created_by='') == []  # an empty name must not mean everyone

    rows = {j['job_id']: j for j in listing(client)}
    assert rows[first]['program'] == 'CHEQUE'
    assert (rows[first]['matched'], rows[first]['records'], rows[first]['generated_passed']) == (150, 150, False)
    assert (rows[first]['attempts'], rows[first]['cost_usd']) == (2, '0.0034')
    assert rows[second]['error'] == 'Took too long.'
    assert rows[old]['program'] == 'Unknown program' and 'created_by' not in rows[old]
    assert 'secret code' not in client.get('/api/v1/jobs').text


def test_the_reviewer_is_recorded_and_survives_a_restart(tmp_path, monkeypatch):
    store = JobStore(tmp_path / 'jobs.json')
    monkeypatch.setattr(main, 'store', store)
    client = TestClient(main.app)
    job_id = store.create(COBOL, created_by='Asha').job_id
    store.update(job_id, finished)
    body = client.post(f'/api/v1/jobs/{job_id}/review', json={'decision': 'accept', 'decided_by': ' Meera '}).json()
    assert body['review']['decided_by'] == 'Meera'
    again = JobStore(tmp_path / 'jobs.json')
    row = again.summaries()[0]
    assert (row.created_by, row.review_state, row.decided_by) == ('Asha', 'accepted', 'Meera')
    report = build_report(again.get(job_id), None, None)
    assert (report['run']['started_by'], report['reviewer']['decided_by']) == ('Asha', 'Meera')
    long = client.post(f'/api/v1/jobs/{job_id}/review', json={'decision': 'accept', 'decided_by': 'x' * 41})
    assert long.status_code == 400
