"""Offline stand-in for Gemini, used when no API key is set and in tests.

It reads the COBOL with simple patterns (rules, traps, input layout). It can only "port"
the bundled samples, by returning their hand-written `reference.py`. Its first attempt
drops ROUNDED (truncates instead), so the repair loop has something to fix; repair
returns the reference. Any other program gets code that raises NotImplementedError.
It is a demo and test fallback, not a translator.
"""

from __future__ import annotations

import re
from decimal import Decimal
from functools import cache
from pathlib import Path

from ..config import settings
from .interface import Analysis, InputField, Mismatch, Rule, Translation, Trap, Usage

TRAP_PATTERNS: list[tuple[str, str, str]] = [
    (r'\bROUNDED\b', 'ROUNDED', 'high'),
    (r'\bCOMP-3\b|\bPACKED-DECIMAL\b', 'COMP-3', 'medium'),
    (r'\bSIZE\s+ERROR\b', 'SIZE ERROR', 'high'),
    (r'\bREDEFINES\b', 'REDEFINES', 'medium'),
    (r'\bPIC\s+S9', 'SIGNED FIELD', 'low'),
]

FIELD = re.compile(r'^\s*\d{2}\s+([A-Z0-9-]+)\s+PIC\s+([^\s.]+)', re.IGNORECASE)

UNKNOWN_PY = """def run(records):
    raise NotImplementedError('The offline fake cannot port this program; set GEMINI_API_KEY.')
"""

UNKNOWN_JAVA = """public class Ported {
    public static void main(String[] args) {
        throw new UnsupportedOperationException("The offline fake cannot port this program; set GEMINI_API_KEY.");
    }
}
"""


def _pic_length(pic: str) -> int:
    length = 0
    for _symbol, count in re.findall(r'([X9AZ*+\-.,$B0/])(?:\((\d+)\))?', pic.upper()):
        length += int(count) if count else 1
    return length


@cache
def _references(samples_dir: Path) -> dict[str, str]:
    found: dict[str, str] = {}
    for folder in sorted(samples_dir.iterdir()) if samples_dir.exists() else []:
        program, reference = folder / 'program.cbl', folder / 'reference.py'
        if program.exists() and reference.exists():
            found[_program_id(program.read_text(encoding='utf-8'))] = reference.read_text(encoding='utf-8')
    return found


def _first_try(code: str) -> str:
    return code.replace('rounded=True', 'rounded=False')


def _program_id(source: str) -> str:
    match = re.search(r'PROGRAM-ID\.\s*([A-Z0-9-]+)', source, re.IGNORECASE)
    return match.group(1).upper() if match else ''


def _java_reference(source: str) -> Path | None:
    program_id = _program_id(source)
    for folder in sorted(settings.samples_dir.iterdir()) if settings.samples_dir.exists() else []:
        program = folder / 'program.cbl'
        reference = folder / 'reference.java'
        if program.exists() and reference.exists() and _program_id(program.read_text(encoding='utf-8')) == program_id:
            return reference
    return None


def _usage(tokens: int) -> Usage:
    return Usage(tokens=tokens, seconds=0.1, cost_usd=Decimal(tokens) * Decimal('0.0000017'))


class FakeModernizer:
    model_name = 'offline-fake (no Gemini key)'

    def analyze(self, cobol_source: str) -> Analysis:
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
        reference = _references(settings.samples_dir).get(_program_id(cobol_source))
        if reference is None:
            return Translation(UNKNOWN_PY, _usage(1200))
        return Translation(_first_try(reference), _usage(1800))

    def repair(
        self, cobol_source: str, analysis: Analysis, previous_code: str, mismatches: list[Mismatch]
    ) -> Translation:
        reference = _references(settings.samples_dir).get(_program_id(cobol_source))
        return Translation(reference if reference is not None else previous_code, _usage(2400))

    def translate_java(self, cobol_source: str, analysis: Analysis) -> Translation:
        program = _java_reference(cobol_source)
        if program is None:
            return Translation('', _usage(1200), UNKNOWN_JAVA)
        code = program.read_text(encoding='utf-8').replace('2, true, 7, false', '2, false, 7, false')
        return Translation('', _usage(1800), code)

    def repair_java(
        self,
        cobol_source: str,
        analysis: Analysis,
        previous_code: str,
        mismatches: list[Mismatch],
        compile_error: str | None = None,
    ) -> Translation:
        program = _java_reference(cobol_source)
        if program is None:
            return Translation('', _usage(2400), previous_code)
        return Translation('', _usage(2400), program.read_text(encoding='utf-8'))

    def one_shot(self, cobol_source: str) -> Translation:
        return self.translate(cobol_source, Analysis(rules=[], traps=[]))
