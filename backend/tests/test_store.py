import json

from app.config import settings
from app.db import open_database
from app.models import Job, MoneyImpact, RecordOutput, Review, RunOutputs
from app.runs import RunFiles, run_files
from app.store import JobStore


def test_jobs_survive_a_restart_and_interrupted_runs_fail(tmp_path):
    path = tmp_path / 'runs.db'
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
    assert second.active_count() == 0


OUTPUTS = RunOutputs(
    records=2,
    matched=1,
    python_error=None,
    java_matched=2,
    rows=[
        RecordOutput(
            record=1,
            input='ACC1  ',
            cobol='FEE=1',
            python='FEE=1',
            match=True,
            diff_fields=[],
            java='FEE=1',
            java_match=True,
            java_diff_fields=[],
        ),
        RecordOutput(
            record=2,
            input='ACC2',
            cobol='FEE=₹2',
            python='FEE=3',
            match=False,
            diff_fields=['FEE'],
            java='FEE=₹2',
            java_match=True,
            java_diff_fields=[],
        ),
    ],
)


def test_every_record_and_output_is_kept_and_input_files_can_be_written_again(tmp_path):
    files = RunFiles(tmp_path / 'runs' / 'j_1', 'j_1', open_database(tmp_path / 'runs.db'))
    assert files.outputs() is None and not files.exists()
    files.save_records(['ACC1  ', 'ACC2'])
    assert not files.exists()  # no COBOL outputs yet
    files.save_expected(['FEE=1', 'FEE=₹2'])
    assert files.exists()
    files.save_outputs(OUTPUTS)
    assert files.outputs() == OUTPUTS
    files.input_path.unlink()
    files.restore_files()
    assert files.input_path.read_text(encoding='utf-8') == 'ACC1  \nACC2\n'


def test_runs_saved_as_files_are_imported_once(tmp_path):
    impact = MoneyImpact(records=5, wrong_records=0, total='0.00', fields=[], unreadable_records=0)
    old = Job(job_id='j_old', status='done', created_at='2026-12-28T10:00:00Z', cobol_source='A', money_impact=impact)
    old.review = Review(state='accepted', decided_at='2026-12-28T11:00:00Z')
    running = Job(job_id='j_running', status='running', cobol_source='B')
    saved = [{'job_id': 'broken'}, old.model_dump(), running.model_dump()]
    del saved[1]['money_impact']['largest']  # older files left this out
    text = json.dumps(saved)
    (tmp_path / 'jobs.json').write_text(text, encoding='utf-8')
    folder = tmp_path / 'runs' / 'j_old'
    folder.mkdir(parents=True)
    (folder / 'input.txt').write_text('ACC1  \nACC2\n', encoding='utf-8')
    (folder / 'expected.txt').write_text('FEE=1\nFEE=₹2\n', encoding='utf-8')
    (folder / 'outputs.json').write_text(OUTPUTS.model_dump_json(), encoding='utf-8')

    path = tmp_path / 'runs.db'
    store = JobStore(path)
    assert [run.job_id for run in store.summaries()] == ['j_running', 'j_old']  # newest first
    assert store.get('j_old').money_impact == impact
    assert store.get('j_running').status == 'failed'
    files = RunFiles(folder, 'j_old', store.db)
    assert files.outputs() == OUTPUTS
    assert files.records() == ['ACC1  ', 'ACC2'] and files.expected() == ['FEE=1', 'FEE=₹2']
    assert [a.action for a in store.activity() if a.job_id == 'j_old'] == ['accepted', 'started']
    assert len(JobStore(path).summaries()) == 2  # not imported a second time
    assert (tmp_path / 'jobs.json').read_text(encoding='utf-8') == text  # the old file is a backup


def test_unreadable_old_file_starts_empty(tmp_path):
    (tmp_path / 'jobs.json').write_text('not json', encoding='utf-8')
    assert JobStore(tmp_path / 'runs.db').summaries() == []


def test_a_failed_change_saves_nothing(tmp_path):
    store = JobStore(tmp_path / 'runs.db')
    job = store.create('SOURCE A')

    def broken(j):
        j.status = 'done'
        raise RuntimeError('stop')

    try:
        store.update(job.job_id, broken)
    except RuntimeError:
        pass
    assert store.get(job.job_id).status == 'queued'
    assert store.create('SOURCE B').status == 'queued'  # the database is still usable


def test_run_files_use_the_work_folder_database():
    assert run_files('j_x', settings).db is run_files('j_y', settings).db
