"""Starts every compiler and program, and can write down what was really started.

record_steps() collects one Step per process: the command, its process id, when it started, how long
it took and its exit code. The Verify new code page shows them as evidence of a live run.
"""

from __future__ import annotations

import re
import subprocess
import time
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from ..models import VerifyStep

_steps: ContextVar[list[VerifyStep] | None] = ContextVar('steps', default=None)


@contextmanager
def record_steps() -> Iterator[list[VerifyStep]]:
    steps: list[VerifyStep] = []
    token = _steps.set(steps)
    try:
        yield steps
    finally:
        _steps.reset(token)


def _readable(command: list[str]) -> str:
    """File names only: the server's folders are nobody's business and hide what matters."""
    names = ' '.join(Path(part).name if '/' in part or '\\' in part else part for part in command)
    return re.sub(r'\b([0-9a-f]{8})[0-9a-f]{56}\b', r'\1...', names)  # folders named by a full SHA-256


def execute(label: str, command: list[str], timeout: float, **options: Any) -> subprocess.CompletedProcess[str]:
    """subprocess.run() with captured text output, noting the process when steps are recorded."""
    started_at = datetime.now(UTC).isoformat(timespec='milliseconds').replace('+00:00', 'Z')
    clock = time.perf_counter()
    exit_code: int | None = None
    with subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, **options) as process:
        try:
            out, err = process.communicate(timeout=timeout)
            exit_code = process.returncode
        except BaseException:
            process.kill()
            process.communicate()
            raise
        finally:
            steps = _steps.get()
            if steps is not None:
                steps.append(
                    VerifyStep(
                        label=label,
                        command=_readable(command),
                        pid=process.pid,
                        started_at=started_at,
                        seconds=round(time.perf_counter() - clock, 3),
                        exit_code=exit_code,
                    )
                )
    return subprocess.CompletedProcess(command, process.returncode, out, err)
