"""Job store kept in memory and saved to a JSON file, so jobs survive a server restart."""

from __future__ import annotations

import json
import logging
import os
import re
import secrets
import shutil
import threading
from collections.abc import Callable
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

from .errors import ApiError
from .models import ApiErrorBody, ErrorDetail, Job, JobSummary, Review, SourceFiles

log = logging.getLogger('parityloop.store')

INTERRUPTED = ApiErrorBody(
    error=ErrorDetail(
        code='TIMEOUT',
        message='The server restarted while this run was in progress. Upload the files again.',
        retryable=True,
    )
)


PROGRAM_ID = re.compile(r'PROGRAM-ID\s*\.\s*["\']?([A-Z0-9_-]+)', re.IGNORECASE)


def summarize(job: Job) -> JobSummary:
    name = PROGRAM_ID.search(job.cobol_source or '')
    parity, generated, review = job.parity, job.generated_parity, job.review or Review()
    attempts = (job.attempts or []) + ((job.java.attempts if job.java else None) or [])
    return JobSummary(
        job_id=job.job_id,
        status=job.status,
        program=name.group(1).upper() if name else 'Unknown program',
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


class JobStore:
    def __init__(self, path: Path | None = None) -> None:
        self._jobs: dict[str, Job] = {}
        self._lock = threading.Lock()
        self._path = path
        if path is not None:
            self._load(path)

    def _load(self, path: Path) -> None:
        if not path.exists():
            return
        try:
            raw = json.loads(path.read_text(encoding='utf-8'))
            if not isinstance(raw, list):
                raise ValueError('not a list of jobs')
        except (OSError, ValueError) as exc:
            log.warning('Could not read %s, starting with no jobs: %s', path, exc)
            self._keep_copy(path)
            return
        jobs = []
        for item in raw:
            try:
                jobs.append(Job.model_validate(item))
            except ValueError as exc:  # one bad job must not hide the others
                log.warning('Skipped a saved job that could not be read: %s', exc)
        if len(jobs) < len(raw):
            self._keep_copy(path)
        for job in jobs:
            if job.status in ('queued', 'running'):
                job.status = 'failed'
                job.error = INTERRUPTED
            if job.java and job.java.status == 'running':
                job.java.status = 'error'
                job.java.error = INTERRUPTED
            self._jobs[job.job_id] = job
        self._save()

    @staticmethod
    def _keep_copy(path: Path) -> None:
        """The next save replaces the file, so what could not be read is kept beside it."""
        try:
            shutil.copyfile(path, path.with_suffix('.unreadable.json'))
        except OSError as exc:
            log.warning('Could not copy %s: %s', path, exc)

    def _save(self) -> None:
        """Writes all jobs atomically. Call with the lock held."""
        if self._path is None:
            return
        self._path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self._path.with_suffix('.tmp')
        data = [job.model_dump() for job in self._jobs.values()]
        tmp.write_text(json.dumps(data), encoding='utf-8')
        os.replace(tmp, self._path)

    def create(self, cobol_source: str, source_files: SourceFiles | None = None, created_by: str | None = None) -> Job:
        job = Job(
            job_id='j_' + secrets.token_hex(6),
            status='queued',
            created_at=datetime.now(UTC).isoformat(timespec='seconds').replace('+00:00', 'Z'),
            created_by=created_by,
            cobol_source=cobol_source,
            source_files=source_files,
            review=Review(),
        )
        with self._lock:
            self._jobs[job.job_id] = job
            self._save()
            return job.model_copy(deep=True)

    def get(self, job_id: str) -> Job:
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None:
                raise ApiError('NOT_FOUND', 'Job not found.')
            return job.model_copy(deep=True)

    def summaries(self, created_by: str | None = None) -> list[JobSummary]:
        """Newest first; only one person's runs when a name is given."""
        with self._lock:
            found = [
                summarize(job)
                for job in self._jobs.values()
                if created_by is None or (job.created_by and job.created_by.casefold() == created_by.casefold())
            ]
        return found[::-1]

    def update(self, job_id: str, change: Callable[[Job], None]) -> Job:
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None:
                raise ApiError('NOT_FOUND', 'Job not found.')
            change(job)
            self._save()
            return job.model_copy(deep=True)

    def active_count(self) -> int:
        with self._lock:
            return sum(
                1
                for j in self._jobs.values()
                if j.status in ('queued', 'running') or (j.java and j.java.status == 'running')
            )
