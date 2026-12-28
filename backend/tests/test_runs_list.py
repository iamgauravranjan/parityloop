"""The runs list behind the Developer and Admin views."""

from urllib.parse import quote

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


def person(name, role='developer'):
    return {'X-User-Name': quote(name), 'X-User-Role': role}


def listing(client, name, role='developer'):
    return client.get('/api/v1/jobs', headers=person(name, role)).json()['jobs']


def test_developer_sees_own_runs_and_admin_sees_all(tmp_path, monkeypatch):
    store = JobStore(tmp_path / 'runs.db')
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

    assert [j['job_id'] for j in listing(client, 'Meera', 'admin')] == [old, second, first]  # newest first
    mine = listing(client, 'asha')
    assert [j['job_id'] for j in mine] == [first]
    assert 'cost_usd' not in mine[0]  # cost is for admins

    rows = {j['job_id']: j for j in listing(client, 'Meera', 'admin')}
    assert rows[first]['program'] == 'CHEQUE'
    assert (rows[first]['matched'], rows[first]['records'], rows[first]['generated_passed']) == (150, 150, False)
    assert (rows[first]['attempts'], rows[first]['cost_usd']) == (2, '0.0034')
    assert rows[second]['error'] == 'Took too long.'
    assert rows[old]['program'] == 'Unknown program' and 'created_by' not in rows[old]
    assert 'secret code' not in client.get('/api/v1/jobs', headers=person('Meera', 'admin')).text


def test_a_developer_cannot_open_the_run_of_someone_else(tmp_path, monkeypatch):
    store = JobStore(tmp_path / 'runs.db')
    monkeypatch.setattr(main, 'store', store)
    client = TestClient(main.app)
    job_id = store.create(COBOL, created_by='आशा').job_id
    unowned = store.create(COBOL).job_id
    store.update(job_id, finished)
    pages = [f'/api/v1/jobs/{job_id}{end}' for end in ('', '/outputs', '/logic', '/report.json', '/report.html')]
    accept = {'json': {'decision': 'accept'}}
    for page in pages:
        assert client.get(page).status_code == 401, page
        refused = client.get(page, headers=person('Ravi'))
        assert (refused.status_code, refused.json()['error']['code']) == (403, 'FORBIDDEN'), page
    assert client.post(f'/api/v1/jobs/{job_id}/review', headers=person('Ravi'), **accept).status_code == 403
    assert store.get(job_id).review.state == 'pending'
    assert client.get(f'/api/v1/jobs/{unowned}', headers=person('Ravi')).status_code == 403
    assert client.get(pages[0], headers=person('आशा')).status_code == 200
    assert client.get(pages[0], headers=person('Meera', 'admin')).status_code == 200
    assert client.get(pages[0], headers=person('Meera', 'owner')).status_code == 401
    assert client.get('/api/v1/jobs').status_code == 401


def test_the_reviewer_is_recorded_and_survives_a_restart(tmp_path, monkeypatch):
    store = JobStore(tmp_path / 'runs.db')
    monkeypatch.setattr(main, 'store', store)
    client = TestClient(main.app)
    job_id = store.create(COBOL, created_by='Asha').job_id
    store.update(job_id, finished)
    review = f'/api/v1/jobs/{job_id}/review'
    client.post(review, json={'decision': 'reject'}, headers=person('Asha'))
    body = client.post(review, json={'decision': 'accept'}, headers=person('Meera', 'admin')).json()
    assert body['review']['decided_by'] == 'Meera'
    again = JobStore(tmp_path / 'runs.db')
    row = again.summaries()[0]
    assert (row.created_by, row.review_state, row.decided_by) == ('Asha', 'accepted', 'Meera')
    report = build_report(again.get(job_id), None, None)
    assert (report['run']['started_by'], report['reviewer']['decided_by']) == ('Asha', 'Meera')

    # The history keeps the first decision too.
    history = client.get('/api/v1/activity', headers=person('Meera', 'admin')).json()['activity']
    assert {(a['person'], a['action']) for a in history} == {
        ('Asha', 'started'),
        ('Asha', 'finished'),
        ('Asha', 'rejected'),
        ('Meera', 'accepted'),
    }
    assert client.get('/api/v1/activity', headers=person('Asha')).status_code == 403
