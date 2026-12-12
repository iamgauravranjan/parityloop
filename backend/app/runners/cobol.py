"""Compile COBOL with GnuCOBOL and run it on an input file."""

from __future__ import annotations

import hashlib
import subprocess
from pathlib import Path

from ..config import Settings
from ..errors import ApiError


def compile_program(source: str, settings: Settings) -> Path:
    """Compiles once per distinct source (cached by hash). Raises COMPILE_ERROR on failure."""
    if not settings.cobc:
        raise ApiError(
            'COMPILE_ERROR',
            'GnuCOBOL (cobc) is not installed on the server, so the COBOL cannot be run.',
        )
    digest = hashlib.sha256(source.encode('utf-8')).hexdigest()[:16]
    build = settings.work_dir / 'build' / digest
    exe = build / 'program.exe'
    if exe.exists():
        return exe
    build.mkdir(parents=True, exist_ok=True)
    src = build / 'program.cbl'
    src.write_text(source, encoding='utf-8', newline='\n')
    try:
        result = subprocess.run(
            [settings.cobc, '-x', '-o', str(exe), str(src)],
            capture_output=True,
            text=True,
            timeout=settings.compile_timeout,
            env=settings.cobol_env(),
            cwd=build,
        )
    except subprocess.TimeoutExpired as exc:
        raise ApiError('TIMEOUT', 'Compiling the COBOL took too long.', retryable=True) from exc
    if result.returncode != 0 or not exe.exists():
        lines = [ln.replace(str(src), 'line') for ln in (result.stderr or result.stdout).splitlines()]
        detail = '; '.join(ln.strip() for ln in lines[:3] if ln.strip())
        raise ApiError(
            'COMPILE_ERROR', f'The COBOL did not compile: {detail}' if detail else 'The COBOL did not compile.'
        )
    return exe


def run_program(exe: Path, input_path: Path, settings: Settings) -> list[str]:
    """Runs the compiled program with INFILE pointing at the records; returns stdout lines."""
    env = settings.cobol_env()
    for name in ('INFILE', 'DD_INFILE', 'dd_INFILE'):
        env[name] = str(input_path)
    try:
        result = subprocess.run(
            [str(exe)],
            capture_output=True,
            text=True,
            timeout=settings.run_timeout,
            env=env,
            cwd=input_path.parent,
        )
    except subprocess.TimeoutExpired as exc:
        raise ApiError(
            'TIMEOUT', 'The COBOL program took too long and was stopped. Try a smaller input file.', retryable=True
        ) from exc
    if result.returncode != 0:
        detail = (result.stderr or '').strip().splitlines()[:2]
        raise ApiError(
            'INVALID_INPUT',
            'The COBOL program stopped with an error on this input' + (f': {"; ".join(detail)}' if detail else '.'),
        )
    return [line.rstrip('\r') for line in result.stdout.split('\n') if line.strip()]
