"""Offline stand-in for Gemini, used when no API key is set and in tests.

It reads the COBOL with simple patterns (rules, traps, input layout) and only knows
how to port the bundled `samples/interest` program. Its first attempt there truncates
instead of rounding, so the repair loop has something to fix.
"""

from __future__ import annotations

import re
from decimal import Decimal

from .interface import Analysis, InputField, Mismatch, Rule, Translation, Trap, Usage

TRAP_PATTERNS: list[tuple[str, str, str]] = [
    (r'\bROUNDED\b', 'ROUNDED', 'high'),
    (r'\bCOMP-3\b|\bPACKED-DECIMAL\b', 'COMP-3', 'medium'),
    (r'\bSIZE\s+ERROR\b', 'SIZE ERROR', 'high'),
    (r'\bREDEFINES\b', 'REDEFINES', 'medium'),
    (r'\bPIC\s+S9', 'SIGNED FIELD', 'low'),
]

FIELD = re.compile(r'^\s*\d{2}\s+([A-Z0-9-]+)\s+PIC\s+([^\s.]+)', re.IGNORECASE)

INTEREST_PY = """from decimal import Decimal, {rounding}


def run(records):
    out = []
    for r in records:
        account = r[0:7]
        balance = Decimal(r[7:16]) / 100
        rate = Decimal(r[16:21]) / 10000
        value = (balance * rate / 12).quantize(Decimal('0.01'), rounding={rounding})
        value = value % Decimal(10 ** 7)
        sign = '-' if value < 0 else ' '
        out.append(f'ACCOUNT={{account}};INTEREST={{sign}}{{abs(value):010.2f}}')
    return out
"""

UNKNOWN_PY = """def run(records):
    raise NotImplementedError('The offline fake cannot port this program; set GEMINI_API_KEY.')
"""


def _pic_length(pic: str) -> int:
    length = 0
    for _symbol, count in re.findall(r'([X9AZ*+\-.,$B0/])(?:\((\d+)\))?', pic.upper()):
        length += int(count) if count else 1
    return length


def _program_id(source: str) -> str:
    match = re.search(r'PROGRAM-ID\.\s*([A-Z0-9-]+)', source, re.IGNORECASE)
    return match.group(1).upper() if match else ''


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
                    length = _pic_length(match.group(2))
                    layout.append(InputField(match.group(1).upper(), offset, length, match.group(2)))
                    offset += length
        return Analysis(rules=rules, traps=traps, input_layout=layout, usage=_usage(900))

    def translate(self, cobol_source: str, analysis: Analysis) -> Translation:
        if _program_id(cobol_source) == 'INTCALC':
            return Translation(INTEREST_PY.format(rounding='ROUND_DOWN'), _usage(1800))
        return Translation(UNKNOWN_PY, _usage(1200))

    def repair(
        self, cobol_source: str, analysis: Analysis, previous_code: str, mismatches: list[Mismatch]
    ) -> Translation:
        if _program_id(cobol_source) == 'INTCALC':
            return Translation(INTEREST_PY.format(rounding='ROUND_HALF_UP'), _usage(2400))
        return Translation(previous_code, _usage(1500))

    def one_shot(self, cobol_source: str) -> Translation:
        return self.translate(cobol_source, Analysis(rules=[], traps=[]))
