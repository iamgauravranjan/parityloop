"""Shrink failing input records to simpler ones that still show the mismatch.

For each numeric field in the input layout, try simpler values (all zeros, ...01, fewer
significant digits) and keep a change only while COBOL and Python still disagree on the
record. Smaller failing inputs make the bug easier to see and to repair.
"""

from __future__ import annotations

import tempfile
import time
from dataclasses import dataclass
from pathlib import Path

from .ai.interface import InputField, Mismatch
from .config import Settings
from .errors import ApiError
from .models import Failure
from .parity import compare
from .runners.cobol import compile_program, run_program
from .runners.python import run_python
from .runners.java import run_java


@dataclass
class Shrunk:
    record: int  # 1-based number of the original failing record
    input_record: str  # the simpler record that still fails
    mismatches: list[Mismatch]


def _key(digits: str) -> tuple[int, int]:
    return (sum(ch != '0' for ch in digits), int(digits))


def simpler_values(digits: str) -> list[str]:
    """Candidate replacements for a run of digits, simplest first, all simpler than `digits`."""
    width = len(digits)
    candidates = {'0' * width, '0' * (width - 1) + '1'}
    significant = [i for i, ch in enumerate(digits) if ch != '0']
    for keep in range(1, len(significant)):
        cut = significant[keep]
        candidates.add(digits[:cut] + '0' * (width - cut))  # keep the leading digits
        candidates.add('0' * cut + digits[cut:])  # keep the trailing digits
    current = _key(digits)
    return sorted((c for c in candidates if _key(c) < current), key=_key)


def numeric_fields(layout: list[InputField], width: int) -> list[InputField]:
    if not layout or sum(f.length for f in layout) > width:
        return []
    return [f for f in layout if '9' in f.pic.upper() and not any(ch in f.pic.upper() for ch in 'XA')]


def _replace(record: str, field: InputField, value: str) -> str:
    return record[: field.start] + value + record[field.start + field.length :]


class _Checker:
    """Runs COBOL and Python on a batch of records; returns each record's mismatches."""

    def __init__(self, source: str, code: str, settings: Settings, target: str = 'python') -> None:
        self.exe = compile_program(source, settings)
        self.code = code
        self.settings = settings
        self.target = target

    def mismatches(self, batch: list[str]) -> list[list[Mismatch]] | None:
        with tempfile.TemporaryDirectory(dir=self.settings.work_dir) as tmp:
            path = Path(tmp) / 'input.txt'
            path.write_text('\n'.join(batch) + '\n', encoding='utf-8', newline='\n')
            try:
                expected = run_program(self.exe, path, self.settings)
            except ApiError:
                return None  # the COBOL rejected a candidate; stop shrinking this record
            if len(expected) != len(batch):
                return None
            run = run_java(self.code, path, self.settings) if self.target == 'java' else run_python(self.code, path, self.settings)
        if run.error is not None:
            return None  # the port crashed on a candidate; a crash is not the mismatch we are shrinking
        result = compare(batch, expected, run.lines, run.error)
        per_record: list[list[Mismatch]] = [[] for _ in batch]
        for mismatch in result.mismatches:
            per_record[mismatch.record - 1].append(mismatch)
        return per_record


def shrink_failures(
    source: str,
    code: str,
    layout: list[InputField],
    mismatches: list[Mismatch],
    settings: Settings,
    limit: int = 3,
    budget_seconds: float = 15.0,
    target: str = 'python',
) -> list[Shrunk]:
    if not mismatches:
        return []
    width = len(mismatches[0].input_record)
    fields = numeric_fields(layout, width)
    if not fields:
        return []
    started = time.monotonic()
    checker = _Checker(source, code, settings, target)
    originals: dict[int, str] = {}
    for m in mismatches:
        if m.record not in originals and len(originals) < limit:
            originals[m.record] = m.input_record

    results: list[Shrunk] = []
    for number, record in originals.items():
        current = record
        for field in fields:
            if time.monotonic() - started > budget_seconds:
                break
            value = current[field.start : field.start + field.length]
            if not value.isdigit():
                continue
            candidates = [_replace(current, field, v) for v in simpler_values(value)]
            if not candidates:
                continue
            outcome = checker.mismatches(candidates)
            if outcome is None:
                continue
            for candidate, found in zip(candidates, outcome, strict=True):
                if found:
                    current = candidate
                    break
        if current == record:
            continue
        final = checker.mismatches([current])
        if final and final[0]:
            renumbered = [Mismatch(number, m.field, current, m.expected, m.got) for m in final[0]]
            results.append(Shrunk(number, current, renumbered))
    return results


def as_failures(shrunk: list[Shrunk]) -> list[Failure]:
    return [
        Failure(record=s.record, field=m.field, expected=m.expected, got=m.got, shrunk=True)
        for s in shrunk
        for m in s.mismatches
    ]
