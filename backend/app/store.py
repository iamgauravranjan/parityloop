"""Runs and their history, saved in the database so they survive a server restart."""

from __future__ import annotations

import json
import logging
import re
import secrets
import sqlite3
from collections.abc import Callable
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

from .db import Database, open_database
from .errors import ApiError
from .models import (
    Activity,
    ApiErrorBody,
    ErrorDetail,
    Job,
    JobSummary,
    LogicReport,
    Review,
    RunOutputs,
    SourceFiles,
)
from .runs import RunFiles

log = logging.getLogger('parityloop.store')

INTERRUPTED = ApiErrorBody(
    error=ErrorDetail(
        code='TIMEOUT',
        message='The server restarted while this run was in progress. Upload the files again.',
        retryable=True,
    )
)


PROGRAM_ID = re.compile(r'PROGRAM-ID\s*\.\s*["\']?([A-Z0-9_-]+)', re.IGNORECASE)


def program_name(job: Job) -> str:
    name = PROGRAM_ID.search(job.cobol_source or '')
    return name.group(1).upper() if name else 'Unknown program'


def summarize(job: Job) -> JobSummary:
    parity, generated, review = job.parity, job.generated_parity, job.review or Review()
    attempts = (job.attempts or []) + ((job.java.attempts if job.java else None) or [])
    return JobSummary(
        job_id=job.job_id,
        status=job.status,
        program=program_name(job),
        created_at=job.created_at,
        created_by=job.created_by,
        model=job.model,
        records=parity.records if parity else None,
        matched=parity.matched if parity else None,
        generated_passed=generated.matched == generated.records if generated else None,
        attempts=len(job.attempts or []),
        cost_usd=str(sum((Decimal(a.cost_usd) for a in attempts), Decimal(0))),
        review_state=review.state,
        decided_by=review.decided_by,
        decided_at=review.decided_at,
        error=job.error.error.message if job.error else None,
    )


ACTIONS = {'accepted': 'accepted', 'edited': 'accepted_with_edits', 'rejected': 'rejected'}


def now() -> str:
    return datetime.now(UTC).isoformat(timespec='seconds').replace('+00:00', 'Z')


def is_active(job: Job) -> bool:
    return job.status in ('queued', 'running') or bool(job.java and job.java.status == 'running')


class JobStore:
    """Runs and their activity history. Without a path the database lives in memory only."""

    def __init__(self, path: Path | None = None) -> None:
        self.db = open_database(path) if path is not None else Database(None)
        if path is not None:
            import_old_files(self, path.parent)
        self._fail_interrupted()

    def _fail_interrupted(self) -> None:
        with self.db.use() as c:
            for row in c.execute('SELECT job_id FROM runs WHERE active = 1').fetchall():
                self.update(row['job_id'], _interrupt)

    def _write(self, c: sqlite3.Connection, job: Job) -> None:
        c.execute(
            """INSERT INTO runs (job_id, created_by, created_by_key, active, summary, data) VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT (job_id) DO UPDATE SET
                active = excluded.active, summary = excluded.summary, data = excluded.data""",
            (
                job.job_id,
                job.created_by,
                job.created_by.casefold() if job.created_by else None,
                is_active(job),
                summarize(job).model_dump_json(),
                job.model_dump_json(),
            ),
        )

    def _log(self, c: sqlite3.Connection, job: Job, action: str, person: str | None, at: str | None = None) -> None:
        c.execute(
            'INSERT INTO activity (at, person, action, job_id, program) VALUES (?, ?, ?, ?, ?)',
            (at or now(), person, action, job.job_id, program_name(job)),
        )

    def add(self, job: Job) -> None:
        with self.db.use() as c:
            self._write(c, job)
            self._log(c, job, 'started', job.created_by, job.created_at)

    def create(self, cobol_source: str, source_files: SourceFiles | None = None, created_by: str | None = None) -> Job:
        job = Job(
            job_id='j_' + secrets.token_hex(6),
            status='queued',
            created_at=now(),
            created_by=created_by,
            cobol_source=cobol_source,
            source_files=source_files,
            review=Review(),
        )
        self.add(job)
        return job

    def get(self, job_id: str) -> Job:
        with self.db.use() as c:
            row = c.execute('SELECT data FROM runs WHERE job_id = ?', (job_id,)).fetchone()
        if row is None:
            raise ApiError('NOT_FOUND', 'Job not found.')
        return Job.model_validate_json(row['data'])

    def update(self, job_id: str, change: Callable[[Job], None]) -> Job:
        """Saves the change, and adds a finished run or a decision to the history in the same step."""
        with self.db.use() as c:
            job = self.get(job_id)
            status, decided_at = job.status, job.review.decided_at if job.review else None
            decided = job.review.state if job.review else 'pending'
            change(job)
            self._write(c, job)
            if job.status != status and job.status in ('done', 'failed'):
                self._log(c, job, 'finished' if job.status == 'done' else 'failed', job.created_by)
            review = job.review
            if review and review.state in ACTIONS and (review.state, review.decided_at) != (decided, decided_at):
                self._log(c, job, ACTIONS[review.state], review.decided_by, review.decided_at)
        return job

    def summaries(self, created_by: str | None = None) -> list[JobSummary]:
        """Newest first; only one person's runs when a name is given."""
        where, values = ('', ()) if created_by is None else ('WHERE created_by_key = ?', (created_by.casefold(),))
        with self.db.use() as c:
            found = c.execute(f'SELECT summary FROM runs {where} ORDER BY id DESC', values).fetchall()
        return [JobSummary.model_validate_json(row['summary']) for row in found]

    def activity(self, limit: int = 200) -> list[Activity]:
        with self.db.use() as c:
            found = c.execute(
                'SELECT at, person, action, job_id, program FROM activity ORDER BY at DESC, id DESC LIMIT ?', (limit,)
            ).fetchall()
        return [Activity(**dict(row)) for row in found]

    def active_count(self) -> int:
        with self.db.use() as c:
            return c.execute('SELECT count(*) FROM runs WHERE active = 1').fetchone()[0]


def _interrupt(job: Job) -> None:
    if job.status in ('queued', 'running'):
        job.status = 'failed'
        job.error = INTERRUPTED
    if job.java and job.java.status == 'running':
        job.java.status = 'error'
        job.java.error = INTERRUPTED


def import_old_files(store: JobStore, folder: Path) -> None:
    """Copies runs saved as files, before there was a database. Runs once; the old files are only read."""
    path = folder / 'jobs.json'
    with store.db.use() as c:
        if not path.exists() or c.execute("SELECT 1 FROM meta WHERE key = 'files_imported'").fetchone():
            return
        try:
            raw = json.loads(path.read_text(encoding='utf-8'))
            if not isinstance(raw, list):
                raise ValueError('not a list of jobs')
        except (OSError, ValueError) as exc:
            log.warning('Could not read %s, so its runs were not imported: %s', path, exc)
            return
        for item in raw:
            try:
                job = Job.model_validate(item)
            except ValueError as exc:  # one bad job must not hide the others
                log.warning('Skipped a saved job that could not be read: %s', exc)
                continue
            store.add(job)
            if job.review and job.review.state in ACTIONS:
                store._log(c, job, ACTIONS[job.review.state], job.review.decided_by, job.review.decided_at)
            _import_outputs(RunFiles(folder / 'runs' / job.job_id, job.job_id, store.db))
        c.execute("INSERT INTO meta (key, value) VALUES ('files_imported', ?)", (now(),))
    log.info('Imported %s saved runs into the database', len(raw))


def _import_outputs(files: RunFiles) -> None:
    def read(name: str) -> str | None:
        path = files.folder / name
        return path.read_text(encoding='utf-8') if path.exists() else None

    try:
        records, expected = read('input.txt'), read('expected.txt')
        outputs, logic = read('outputs.json'), read('logic.json')
        if records is not None:
            lines = records.removesuffix('\n').split('\n')
            with files.db.use() as c:
                c.executemany(
                    'INSERT OR REPLACE INTO records (job_id, record, input) VALUES (?, ?, ?)',
                    [(files.job_id, n, line) for n, line in enumerate(lines, 1)],
                )
        if expected is not None:
            files.save_expected(expected.removesuffix('\n').split('\n'))
        if outputs:
            files.save_outputs(RunOutputs.model_validate_json(outputs))
        if logic:
            files.save_logic(LogicReport.model_validate_json(logic))
    except (OSError, ValueError) as exc:
        log.warning('Could not import every output of run %s: %s', files.job_id, exc)
