"""Runs a generated port in either target language, with one result type for both."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from ..config import Settings
from .java import run_java
from .python import PythonRun, run_python

Target = Literal['python', 'java']
PortRun = PythonRun  # lines printed, and the error when the port crashed or timed out


def run_port(code: str, input_path: Path, settings: Settings, target: Target = 'python') -> PortRun:
    if target == 'java':
        run = run_java(code, input_path, settings)
        return PortRun(run.lines, run.error)
    return run_python(code, input_path, settings)
