"""Run generated Python in a separate process with a time limit.

This isolates crashes and endless loops; it is not a security sandbox. Only run
code produced for open-source or synthetic programs.
"""

from __future__ import annotations

import re
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

from ..config import Settings

SHIM = r"""
import importlib.util, sys, traceback
sys.path.insert(0, sys.argv[1])
spec = importlib.util.spec_from_file_location('ported', sys.argv[2])
module = importlib.util.module_from_spec(spec)
try:
    spec.loader.exec_module(module)
    with open(sys.argv[3], encoding='utf-8') as f:
        records = f.read().split('\n')
    if records and records[-1] == '':
        records.pop()
    lines = module.run(records)
    sys.stdout.write('\n'.join(str(line) for line in lines) + '\n')
except BaseException:
    sys.stderr.write(traceback.format_exc())
    sys.exit(3)
"""


@dataclass
class PythonRun:
    lines: list[str]
    error: str | None = None  # last line of the traceback, or a timeout note


def _describe(trace: list[str]) -> str:
    """The last traceback line plus where in the port it happened, which repair needs."""
    if not trace:
        return 'The Python stopped with an error.'
    places = re.findall(r'ported\.py", line (\d+), in (\S+)', '\n'.join(trace))
    where = f' (line {places[-1][0]}, in {places[-1][1]})' if places else ''
    return trace[-1] + where


def run_python(code: str, input_path: Path, settings: Settings) -> PythonRun:
    with tempfile.TemporaryDirectory(dir=settings.work_dir) as tmp:
        module = Path(tmp) / 'ported.py'
        module.write_text(code, encoding='utf-8')
        shim = Path(tmp) / 'shim.py'
        shim.write_text(SHIM, encoding='utf-8')
        try:
            result = subprocess.run(
                [sys.executable, '-I', str(shim), str(settings.runtime_dir), str(module), str(input_path)],
                capture_output=True,
                text=True,
                timeout=settings.run_timeout,
                cwd=tmp,
            )
        except subprocess.TimeoutExpired:
            return PythonRun([], f'The Python took longer than {settings.run_timeout:g} seconds.')
    if result.returncode != 0:
        trace = (result.stderr or '').strip().splitlines()
        return PythonRun([], _describe(trace))
    return PythonRun([line.rstrip('\r') for line in result.stdout.split('\n') if line.strip()])
