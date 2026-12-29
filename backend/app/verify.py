"""Verify new code: runs the COBOL and one port again, now, and returns the evidence.

Everything is compiled and run in a new empty folder, so no cached program or saved output is used.
"""

from __future__ import annotations

import hashlib
import platform
import re
import subprocess
import tempfile
from dataclasses import replace
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path
from threading import BoundedSemaphore

from .cobol_source import check_records_fit, read_input_file
from .config import Settings
from .errors import ApiError
from .models import Job, Verification, VerifyRow
from .parity import compare
from .runners.cobol import CobolProgram
from .runners.java import java_tools
from .runners.port import PortRun, Target, run_port
from .runners.process import record_steps

SHOWN_MATCHES = 5
SHOWN_FAILURES = 20
slots = BoundedSemaphore(2)  # compilers are heavy; later requests wait their turn


@lru_cache
def _version(exe: str, flag: str) -> str:
    result = subprocess.run([exe, flag], capture_output=True, text=True, timeout=20)
    lines = (result.stdout or result.stderr).strip().splitlines()
    return lines[0] if lines else Path(exe).name


def new_code(job: Job, target: Target) -> str:
    """The code a person would take away: the reviewer's edit when there is one."""
    if target == 'java':
        code = job.java.java_code if job.java else None
    else:
        edited = job.review.edited_code if job.review and job.review.state == 'edited' else None
        code = edited or job.python_code
    if not code:
        raise ApiError('INVALID_INPUT', f'This run has no {target.capitalize()} code to verify.')
    return code


def first_compile_error(message: str) -> str:
    """javac's first complaint as one line, without the server's folders."""
    found = re.search(r'Ported\.java:(\d+): error: (.+)', message)
    return f'line {found[1]}: {found[2].strip()}' if found else 'it does not compile.'


def run_fresh_port(code: str, input_path: Path, settings: Settings, target: Target) -> PortRun:
    """Code that does not compile is a failed check with a reason, not a failed request."""
    try:
        return run_port(code, input_path, settings, target)
    except ApiError as exc:
        if exc.code != 'COMPILE_ERROR':
            raise
        return PortRun([], first_compile_error(exc.message))


def check_own_record(record: str, width: int, source: str) -> None:
    if not record.isascii() or not record.isprintable():
        raise ApiError('INVALID_INPUT', 'Your record must be one line of plain ASCII text.')
    if len(record) != width:
        raise ApiError('INVALID_INPUT', f'Your record has {len(record)} characters, but this program reads {width}.')
    try:
        check_records_fit([record], source, read_input_file(source))
    except ApiError as exc:
        raise ApiError(exc.code, exc.message.replace('Line 1 of the input file', 'Your record')) from exc


def verify(
    job: Job,
    records: list[str],
    target: Target,
    own_record: str | None,
    settings: Settings,
    changed_code: str | None = None,
) -> Verification:
    source, original = job.cobol_source or '', new_code(job, target)
    code = changed_code or original
    if not records:
        raise ApiError('INVALID_INPUT', 'The test inputs for this run are no longer on the server.')
    if own_record:
        check_own_record(own_record, len(records[0]), source)
        records = [*records, own_record]
    if target == 'java':
        java_tools(settings)  # a missing JDK is our problem, not a fault in the code

    checked_at = datetime.now(UTC).isoformat(timespec='seconds').replace('+00:00', 'Z')
    with (
        slots,
        record_steps() as steps,
        # A virus scanner can still hold a new .exe for a moment on Windows.
        tempfile.TemporaryDirectory(dir=settings.work_dir, prefix='verify-', ignore_cleanup_errors=True) as tmp,
    ):
        fresh = replace(settings, work_dir=Path(tmp))
        input_path = Path(tmp) / 'input.txt'
        input_path.write_text('\n'.join(records) + '\n', encoding='utf-8', newline='\n')
        cobol = CobolProgram(source, fresh).run(input_path)
        port = run_fresh_port(code, input_path, fresh, target)

    result = compare(records, cobol, port.lines, port.error)
    differing: dict[int, list[str]] = {}
    for m in result.mismatches:
        differing.setdefault(m.record, []).append(m.field)
    shown = {*range(1, min(SHOWN_MATCHES, len(records)) + 1), *list(differing)[:SHOWN_FAILURES]}
    if own_record:
        shown.add(len(records))
    return Verification(
        target=target,
        checked_at=checked_at,
        changed=code != original,
        code_sha256=hashlib.sha256(code.encode('utf-8')).hexdigest(),
        cobol_runtime=_version(settings.cobc or 'cobc', '--version'),
        port_runtime=_version(settings.java or 'java', '-version')
        if target == 'java'
        else f'Python {platform.python_version()}',
        records=len(records),
        matched=result.parity.matched,
        error=port.error,
        steps=steps,
        rows=[
            VerifyRow(
                record=n,
                input=records[n - 1],
                cobol=cobol[n - 1] if n <= len(cobol) else None,
                output=port.lines[n - 1] if n <= len(port.lines) else None,
                match=n not in differing,
                diff_fields=differing.get(n, []),
                own=bool(own_record) and n == len(records),
            )
            for n in sorted(shown)
        ],
    )
