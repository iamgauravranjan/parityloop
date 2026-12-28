"""Job store kept in memory and saved to a JSON file, so jobs survive a server restart."""

from __future__ import annotations

import json
import logging
import os
import secrets
import threading
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

from .errors import ApiError
from .models import ApiErrorBody, ErrorDetail, Job, Review, SourceFiles

log = logging.getLogger('parityloop.store')

INTERRUPTED = ApiErrorBody(
    error=ErrorDetail(
        code='TIMEOUT',
        message='The server restarted while this run was in progress. Upload the files again.',
        retryable=True,
    )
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
            jobs = [Job.model_validate(item) for item in raw]
        except (OSError, ValueError) as exc:
            log.warning('Could not read %s, starting with no jobs: %s', path, exc)
            return
        for job in jobs:
            if job.status in ('queued', 'running'):
                job.status = 'failed'
                job.error = INTERRUPTED
            if job.java and job.java.status == 'running':
                job.java.status = 'error'
                job.java.error = INTERRUPTED
            self._jobs[job.job_id] = job
        self._save()

    def _save(self) -> None:
        """Writes all jobs atomically. Call with the lock held."""
        if self._path is None:
            return
        self._path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self._path.with_suffix('.tmp')
        data = [job.model_dump(exclude_none=True) for job in self._jobs.values()]
        tmp.write_text(json.dumps(data), encoding='utf-8')
        os.replace(tmp, self._path)

    def create(self, cobol_source: str, source_files: SourceFiles | None = None) -> Job:
        job = Job(
            job_id='j_' + secrets.token_hex(6),
            status='queued',
            created_at=datetime.now(UTC).isoformat(timespec='seconds').replace('+00:00', 'Z'),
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
