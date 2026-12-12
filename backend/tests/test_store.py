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
