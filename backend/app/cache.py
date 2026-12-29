"""The last port Gemini made of each program that matched the COBOL, kept for when Gemini is down.

Only Gemini's answer is reused. The code is still run and compared on the records uploaded now, so a
cached port gets a fresh verdict. Answers of the offline fake are never saved.
"""

from __future__ import annotations

import hashlib
import logging
import os
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path

from pydantic import BaseModel

from .ai.interface import AIError, Analysis, InputField, Mismatch, Modernizer, Rule, Translation, Trap
from .ai.java_layout import readable_java
from .config import Settings

log = logging.getLogger('parityloop.cache')


class CachedAnswer(BaseModel):
    model: str
    saved_at: str
    rules: list[dict]
    traps: list[dict]
    input_layout: list[dict]
    python_code: str
    java_code: str | None = None


def _path(source: str, settings: Settings) -> Path:
    return settings.work_dir / 'cache' / f'{hashlib.sha256(source.encode("utf-8")).hexdigest()}.json'


def load(source: str, settings: Settings) -> CachedAnswer | None:
    path = _path(source, settings)
    try:
        return CachedAnswer.model_validate_json(path.read_text(encoding='utf-8')) if path.exists() else None
    except (OSError, ValueError) as exc:
        log.warning('Could not read the cached port %s: %s', path.name, exc)
        return None


def _write(source: str, answer: CachedAnswer, settings: Settings) -> None:
    path = _path(source, settings)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix('.tmp')
        tmp.write_text(answer.model_dump_json(), encoding='utf-8')
        os.replace(tmp, path)
    except OSError as exc:
        log.warning('Could not save the port for later: %s', exc)


def save_python(source: str, modernizer: Modernizer, analysis: Analysis, code: str, settings: Settings) -> None:
    if not getattr(modernizer, 'cacheable', True):
        return
    answer = CachedAnswer(
        model=modernizer.model_name,
        saved_at=datetime.now(UTC).isoformat(timespec='seconds').replace('+00:00', 'Z'),
        rules=[asdict(r) for r in analysis.rules],
        traps=[asdict(t) for t in analysis.traps],
        input_layout=[asdict(f) for f in analysis.input_layout],
        python_code=code,
    )
    before = load(source, settings)
    if before:
        answer.java_code = before.java_code
    _write(source, answer, settings)


def save_java(source: str, modernizer: Modernizer, code: str, settings: Settings) -> None:
    answer = load(source, settings) if getattr(modernizer, 'cacheable', True) else None
    if answer:
        answer.java_code = code
        _write(source, answer, settings)


class CachedModernizer:
    """Answers from the cache. It cannot repair, so it is used for a single attempt."""

    cacheable = False

    def __init__(self, answer: CachedAnswer, reason: AIError) -> None:
        self.answer, self.reason = answer, reason
        self.model_name = answer.model

    def analyze(self, cobol_source: str) -> Analysis:
        a = self.answer
        return Analysis(
            [Rule(**r) for r in a.rules], [Trap(**t) for t in a.traps], [InputField(**f) for f in a.input_layout]
        )

    def translate(self, cobol_source: str, analysis: Analysis) -> Translation:
        return Translation(self.answer.python_code)

    def translate_java(self, cobol_source: str, analysis: Analysis) -> Translation:
        if self.answer.java_code is None:
            raise self.reason
        return Translation('', java_code=readable_java(self.answer.java_code))

    def repair(self, cobol_source, analysis, previous_code, mismatches: list[Mismatch]) -> Translation:
        raise self.reason

    def repair_java(
        self, cobol_source, analysis, previous_code, mismatches: list[Mismatch], compile_error=None
    ) -> Translation:
        raise self.reason

    def one_shot(self, cobol_source: str) -> Translation:
        raise self.reason


class NoModernizer(CachedModernizer):
    """Stands in when no AI is configured: every call fails, so a run falls back to the cache or says why."""

    def __init__(self, reason: AIError) -> None:
        self.reason = reason
        self.model_name = 'none'

    def analyze(self, cobol_source: str) -> Analysis:
        raise self.reason
