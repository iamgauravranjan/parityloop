"""In-memory job store. Jobs live as long as the server process."""

from __future__ import annotations

import secrets
import threading
from collections.abc import Callable
from datetime import UTC, datetime

from .errors import ApiError
from .models import Job, Review


class JobStore:
    def __init__(self) -> None:
        self._jobs: dict[str, Job] = {}
        self._lock = threading.Lock()

    def create(self, cobol_source: str) -> Job:
        job = Job(
            job_id='j_' + secrets.token_hex(6),
            status='queued',
            created_at=datetime.now(UTC).isoformat(timespec='seconds').replace('+00:00', 'Z'),
            cobol_source=cobol_source,
            review=Review(),
        )
        with self._lock:
            self._jobs[job.job_id] = job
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
            return job.model_copy(deep=True)

    def active_count(self) -> int:
        with self._lock:
            return sum(1 for j in self._jobs.values() if j.status in ('queued', 'running'))
