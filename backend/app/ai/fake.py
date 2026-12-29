"""Offline stand-in for Gemini, used when no API key is set and in tests.

It reads the COBOL with simple patterns (rules, traps, input layout). It can only "port"
the bundled samples, by returning their hand-written `reference.py` and `reference.java`. Its first attempt
drops ROUNDED (truncates instead), so the repair loop has something to fix; repair
returns the reference. Any other program is refused with a clear message.
It is a demo and test fallback, not a translator.
"""

from __future__ import annotations

import re
from decimal import Decimal
from functools import cache
from pathlib import Path

from ..cobol_source import code_lines
from ..config import settings
from .interface import AIError, Analysis, InputField, Mismatch, Rule, Translation, Trap, Usage

TRAP_PATTERNS: list[tuple[str, str, str]] = [
    (r'\bROUNDED\b', 'ROUNDED', 'high'),
    (r'\bCOMP-3\b|\bPACKED-DECIMAL\b', 'COMP-3', 'medium'),
    (r'\bSIZE\s+ERROR\b', 'SIZE ERROR', 'high'),
    (r'\bREDEFINES\b', 'REDEFINES', 'medium'),
    (r'\bPIC\s+S9', 'SIGNED FIELD', 'low'),
]

FIELD = re.compile(r'^\s*\d{2}\s+([A-Z0-9-]+)\s+PIC\s+([^\s.]+)', re.IGNORECASE)


def _pic_length(pic: str) -> int:
    length = 0
    for _symbol, count in re.findall(r'([X9AZ*+\-.,$B0/])(?:\((\d+)\))?', pic.upper()):
        length += int(count) if count else 1
    return length


@cache
def _references(samples_dir: Path, name: str = 'reference.py') -> dict[str, str]:
    found: dict[str, str] = {}
    for folder in sorted(samples_dir.iterdir()) if samples_dir.exists() else []:
        program, reference = folder / 'program.cbl', folder / name
        if program.exists() and reference.exists():
            found[_code(program.read_text(encoding='utf-8'))] = reference.read_text(encoding='utf-8')
    return found


def _first_try(code: str) -> str:
    # Java passes `rounded` as the third argument of CobolDecimal.compute(value, places, rounded, ...).
    return code.replace('rounded=True', 'rounded=False').replace(', true, ', ', false, ')


def _code(source: str) -> str:
    """The program without comments and spacing, so an edited sample is not mistaken for the original."""
    return '\n'.join(' '.join(line.split()) for _, line in code_lines(source))


def _reference(source: str, name: str = 'reference.py') -> str:
    reference = _references(settings.samples_dir, name).get(_code(source))
    if reference is None:
        raise AIError(
            'GEMINI_UNAVAILABLE',
            'Gemini is not active on this server. Offline practice mode can only port the bundled samples, '
            'so this program was not converted.',
            retryable=False,
        )
    return reference


def can_port(source: str) -> bool:
    return _code(source) in _references(settings.samples_dir)


def _usage(tokens: int) -> Usage:
    return Usage(tokens=tokens, seconds=0.1, cost_usd=Decimal(tokens) * Decimal('0.0000017'))


class FakeModernizer:
    model_name = 'Offline practice mode (not Gemini)'
    cacheable = False  # never shown later as a cached Gemini answer

    def analyze(self, cobol_source: str) -> Analysis:
        _reference(cobol_source)  # refuse unknown programs before doing any work
        lines = cobol_source.split('\n')
        traps: list[Trap] = []
        rules: list[Rule] = []
        layout: list[InputField] = []
        in_fd = False
        offset = 0
        for number, line in enumerate(lines, start=1):
            upper = line.upper()
            for pattern, kind, severity in TRAP_PATTERNS:
                if re.search(pattern, upper):
                    traps.append(Trap(number, kind, severity))  # type: ignore[arg-type]
            if re.search(r'\bCOMPUTE\b', upper):
                rounded = 'ROUNDED' in upper
                rules.append(
                    Rule(
                        id=f'r{len(rules) + 1}',
                        text=' '.join(line.split()).rstrip('.'),
                        cobol_lines=[number],
                        needs_review=rounded,
                        reason='Rounding must match COBOL ROUNDED exactly' if rounded else None,
                    )
                )
            if re.match(r'^\s*FD\s', upper):
                in_fd = True
            elif re.search(r'WORKING-STORAGE|PROCEDURE DIVISION', upper):
                in_fd = False
            elif in_fd:
                match = FIELD.match(line)
                if match:
                    length = _pic_length(match.group(2)) + (1 if 'SEPARATE' in upper else 0)
                    layout.append(InputField(match.group(1).upper(), offset, length, match.group(2)))
                    offset += length
        return Analysis(rules=rules, traps=traps, input_layout=layout, usage=_usage(900))

    def translate(self, cobol_source: str, analysis: Analysis) -> Translation:
        return Translation(_first_try(_reference(cobol_source)), _usage(1800))

    def repair(
        self, cobol_source: str, analysis: Analysis, previous_code: str, mismatches: list[Mismatch]
    ) -> Translation:
        return Translation(_reference(cobol_source), _usage(2400))

    def translate_java(self, cobol_source: str, analysis: Analysis) -> Translation:
        return Translation('', _usage(1800), _first_try(_reference(cobol_source, 'reference.java')))

    def repair_java(
        self,
        cobol_source: str,
        analysis: Analysis,
        previous_code: str,
        mismatches: list[Mismatch],
        compile_error: str | None = None,
    ) -> Translation:
        return Translation('', _usage(2400), _reference(cobol_source, 'reference.java'))

    def one_shot(self, cobol_source: str) -> Translation:
        return self.translate(cobol_source, Analysis(rules=[], traps=[]))
