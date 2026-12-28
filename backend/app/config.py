"""Settings read from the environment (and backend/.env when present)."""

from __future__ import annotations

import os
import shutil
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BACKEND_DIR / '.env')


def _find_cobc() -> str | None:
    explicit = os.environ.get('COBC')
    if explicit:
        return explicit
    on_path = shutil.which('cobc')
    if on_path:
        return on_path
    msys = Path(r'C:\msys64\ucrt64\bin\cobc.exe')
    return str(msys) if msys.exists() else None


def _find_java(name: str) -> str | None:
    """java or javac: from JAVA / JAVAC, JAVA_HOME, PATH, or the usual Windows JDK folders."""
    explicit = os.environ.get(name.upper())
    if explicit:
        return explicit
    home = os.environ.get('JAVA_HOME')
    found = shutil.which(name, path=str(Path(home) / 'bin')) if home else None
    if found or (found := shutil.which(name)):
        return found
    # A JDK installed while this terminal was open is not on its PATH yet.
    installed = [
        exe
        for folder in ('Microsoft', 'Eclipse Adoptium', 'Java')
        for exe in Path('C:/Program Files', folder).glob(f'jdk-2*/bin/{name}.exe')
    ]
    return str(max(installed)) if installed else None


@dataclass(frozen=True)
class Settings:
    work_dir: Path
    samples_dir: Path
    runtime_dir: Path
    cobc: str | None
    java: str | None
    javac: str | None
    java_target: bool  # also port to Java; costs at least one more Gemini call per run
    max_attempts: int
    compile_timeout: float
    run_timeout: float
    max_upload_bytes: int
    max_active_jobs: int

    def cobol_env(self) -> dict[str, str]:
        """Environment for cobc and compiled programs (adds MSYS2 paths on Windows)."""
        env = dict(os.environ)
        if not self.cobc:
            return env
        bin_dir = Path(self.cobc).parent
        env['PATH'] = str(bin_dir) + os.pathsep + env.get('PATH', '')
        share = bin_dir.parent / 'share' / 'gnucobol'
        if share.exists():
            env.setdefault('COB_CONFIG_DIR', str(share / 'config'))
            env.setdefault('COB_COPY_DIR', str(share / 'copy'))
        return env


def load_settings() -> Settings:
    work = Path(os.environ.get('PARITYLOOP_WORK_DIR', BACKEND_DIR / '.work'))
    work.mkdir(parents=True, exist_ok=True)
    return Settings(
        work_dir=work,
        samples_dir=BACKEND_DIR / 'samples',
        runtime_dir=BACKEND_DIR / 'app' / 'runtime',
        cobc=_find_cobc(),
        java=_find_java('java'),
        javac=_find_java('javac'),
        java_target=os.environ.get('PARITYLOOP_JAVA', 'on').lower() != 'off',
        max_attempts=int(os.environ.get('MAX_ATTEMPTS', '3')),
        compile_timeout=float(os.environ.get('COMPILE_TIMEOUT', '60')),
        run_timeout=float(os.environ.get('RUN_TIMEOUT', '20')),
        max_upload_bytes=1_000_000,
        max_active_jobs=int(os.environ.get('MAX_ACTIVE_JOBS', '4')),
    )


settings = load_settings()
