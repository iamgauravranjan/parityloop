"""Compile COBOL with GnuCOBOL and run it on an input file."""

from __future__ import annotations

import hashlib
import subprocess
import tempfile
from pathlib import Path

from ..cobol_source import InputFile, read_input_file
from ..config import Settings
from ..errors import ApiError


def compile_program(source: str, settings: Settings, trace: bool = False) -> Path:
    """Compiles once per distinct source (cached by hash). Raises COMPILE_ERROR on failure."""
    if not settings.cobc:
        raise ApiError(
            'COMPILE_ERROR',
            'GnuCOBOL (cobc) is not installed on the server, so the COBOL cannot be run.',
        )
    digest = hashlib.sha256(source.encode('utf-8')).hexdigest()[:16]
    build = settings.work_dir / 'build' / (digest + ('-trace' if trace else ''))
    exe = build / 'program.exe'
    if exe.exists():
        return exe
    build.mkdir(parents=True, exist_ok=True)
    src = build / 'program.cbl'
    src.write_text(source, encoding='utf-8', newline='\n')
    try:
        result = subprocess.run(
            [settings.cobc, '-x', *(['-ftraceall'] if trace else []), '-o', str(exe), str(src)],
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


class CobolProgram:
    """A compiled program plus how it reads its input file."""

    def __init__(self, source: str, settings: Settings, trace: bool = False) -> None:
        self.file = read_input_file(source)
        self.exe = compile_program(source, settings, trace)
        self.settings = settings

    def run(self, input_path: Path, trace_to: Path | None = None, timeout: float | None = None) -> list[str]:
        data = input_path.read_bytes()
        if not self.file.line_sequential:
            data = data.replace(b'\n', b'')  # record sequential files have no line ends
        # A private folder holding the records under the name the program opens, because
        # GnuCOBOL does not map names with a dot, such as "TXN.DAT", through the environment.
        with tempfile.TemporaryDirectory(dir=self.settings.work_dir) as tmp:
            path = Path(tmp) / self.file.assign
            path.write_bytes(data)
            return run_program(self.exe, path, self.settings, self.file, trace_to, timeout)


def run_program(
    exe: Path,
    input_path: Path,
    settings: Settings,
    file: InputFile | None = None,
    trace_to: Path | None = None,
    timeout: float | None = None,
) -> list[str]:
    """Runs the compiled program with its input file name pointing at the records; returns stdout lines."""
    env = settings.cobol_env()
    input_path = input_path.resolve()  # the program runs in another folder
    assign = file.assign if file else 'INFILE'
    for name in (f'DD_{assign}', f'dd_{assign}'):
        env[name] = str(input_path)
    env.setdefault(assign, str(input_path))  # never replace a real variable such as PATH
    if trace_to is not None:  # one 'line|statement' per executed statement
        env |= {'COB_SET_TRACE': 'Y', 'COB_TRACE_FILE': str(trace_to.resolve()), 'COB_TRACE_FORMAT': '%L|%S'}
    try:
        result = subprocess.run(
            [str(exe)],
            stdin=subprocess.DEVNULL,  # an ACCEPT must not wait for a keyboard
            capture_output=True,
            text=True,
            timeout=timeout or settings.run_timeout,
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
