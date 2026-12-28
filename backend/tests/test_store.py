import json

from app.models import MoneyImpact
from app.store import JobStore


def test_jobs_survive_a_restart_and_interrupted_runs_fail(tmp_path):
    path = tmp_path / 'jobs.json'
    first = JobStore(path)
    finished = first.create('SOURCE A')
    first.update(finished.job_id, lambda job: setattr(job, 'status', 'done'))
    interrupted = first.create('SOURCE B')
    first.update(interrupted.job_id, lambda job: setattr(job, 'status', 'running'))

    second = JobStore(path)
    assert second.get(finished.job_id).status == 'done'
    assert second.get(finished.job_id).cobol_source == 'SOURCE A'
    again = second.get(interrupted.job_id)
    assert again.status == 'failed'
    assert again.error is not None and again.error.error.code == 'TIMEOUT'


def test_unreadable_file_starts_empty(tmp_path):
    path = tmp_path / 'jobs.json'
    path.write_text('not json', encoding='utf-8')
    assert JobStore(path).active_count() == 0


def test_a_run_whose_first_python_was_right_survives_a_restart(tmp_path):
    path = tmp_path / 'jobs.json'
    store = JobStore(path)
    job = store.create('SOURCE A')
    impact = MoneyImpact(records=5, wrong_records=0, total='0.00', fields=[], unreadable_records=0)
    store.update(job.job_id, lambda j: setattr(j, 'money_impact', impact))
    assert JobStore(path).get(job.job_id).money_impact == impact

    # Files written before the fix left out the empty "largest".
    saved = json.loads(path.read_text(encoding='utf-8'))
    del saved[0]['money_impact']['largest']
    path.write_text(json.dumps(saved), encoding='utf-8')
    assert JobStore(path).get(job.job_id).money_impact == impact


def test_one_unreadable_job_does_not_hide_the_others(tmp_path):
    path = tmp_path / 'jobs.json'
    job = JobStore(path).create('SOURCE A')
    text = json.dumps([{'job_id': 'broken'}, *json.loads(path.read_text(encoding='utf-8'))])
    path.write_text(text, encoding='utf-8')
    assert JobStore(path).get(job.job_id).cobol_source == 'SOURCE A'
    assert path.with_suffix('.unreadable.json').read_text(encoding='utf-8') == text
