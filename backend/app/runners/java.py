"""Compile and run Java ports in separate processes."""

from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

from ..config import Settings
from ..errors import ApiError


@dataclass
class JavaRun:
    lines: list[str]
    error: str | None = None


def java_tools(settings: Settings) -> tuple[str, str]:
    javac = settings.javac
    java = settings.java
    if not javac:
        raise ApiError('COMPILE_ERROR', 'javac is missing. Install JDK 21 or set JAVAC.', retryable=False)
    if not java:
        raise ApiError('COMPILE_ERROR', 'java is missing. Install JDK 21 or set JAVA.', retryable=False)
    return javac, java


def _minimal_env() -> dict[str, str]:
    env: dict[str, str] = {}
    for name in ('SYSTEMROOT', 'SystemRoot', 'WINDIR', 'JAVA_HOME', 'PATH'):
        value = os.environ.get(name)
        if value:
            env[name] = value
    return env


def _compile(code: str, settings: Settings) -> Path:
    javac, _ = java_tools(settings)
    digest = hashlib.sha256(code.encode('utf-8')).hexdigest()
    cache = settings.work_dir / '.java-cache' / digest
    marker = cache / '.compiled'
    if marker.exists():
        return cache
    cache.mkdir(parents=True, exist_ok=True)
    source = cache / 'Ported.java'
    source.write_text(code, encoding='utf-8')
    try:
        result = subprocess.run(
            [javac, '--release', '21', '-d', str(cache),
             str(settings.runtime_dir / 'CobolDecimal.java'), str(source)],
            capture_output=True,
            text=True,
            timeout=settings.compile_timeout,
            env=_minimal_env(),
        )
    except subprocess.TimeoutExpired:
        raise ApiError('COMPILE_ERROR', f'Java compilation took longer than {settings.compile_timeout:g} seconds.',
                       retryable=False)
    if result.returncode != 0:
        detail = (result.stderr or result.stdout).strip()
        raise ApiError('COMPILE_ERROR', f'Java compile error: {detail or "javac failed"}', retryable=False)
    marker.write_text('ok', encoding='ascii')
    return cache


def run_java(code: str, input_path: Path, settings: Settings) -> JavaRun:
    try:
        cache = _compile(code, settings)
        _, java = java_tools(settings)
        result = subprocess.run(
            [java, '-Xmx128m', '-cp', str(cache), 'Ported', str(input_path)],
            capture_output=True,
            text=True,
            timeout=settings.run_timeout,
            cwd=cache,
            env=_minimal_env(),
        )
    except ApiError:
        raise
    except subprocess.TimeoutExpired:
        return JavaRun([], f'The Java port took longer than {settings.run_timeout:g} seconds.')
    if result.returncode != 0:
        detail = (result.stderr or result.stdout).strip().splitlines()
        return JavaRun([], detail[-1] if detail else 'The Java port stopped with an error.')
    return JavaRun([line.rstrip('\r') for line in result.stdout.split('\n') if line.strip()])
