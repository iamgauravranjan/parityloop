"""Compare COBOL and Python outputs field by field, numbers as exact decimals."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

from .ai.interface import Mismatch
from .models import Failure, Parity

MAX_REPORTED = 50  # failures kept in the job; the count of matched records covers the rest


def parse_line(line: str) -> dict[str, str]:
    """'A=1;B= 0002.50' -> {'A': '1', 'B': '0002.50'}. Values are trimmed."""
    fields: dict[str, str] = {}
    for part in line.split(';'):
        if '=' in part:
            key, value = part.split('=', 1)
            fields[key.strip()] = value.strip()
        elif part.strip():
            fields.setdefault('_', part.strip())
    return fields


def as_decimal(value: str) -> Decimal | None:
    text = value.strip()
    if text.endswith('-') and len(text) > 1:  # trailing sign, e.g. 0010.25-
        text = '-' + text[:-1]
    elif text.endswith('+') and len(text) > 1:
        text = text[:-1]
    try:
        number = Decimal(text)
    except InvalidOperation:
        return None
    return number if number.is_finite() else None


def same_value(expected: str, got: str) -> bool:
    a, b = as_decimal(expected), as_decimal(got)
    if a is not None and b is not None:
        return a == b
    return expected.strip() == got.strip()


@dataclass
class Comparison:
    parity: Parity
    mismatches: list[Mismatch]  # every mismatch, for the repair prompt

    @property
    def passed(self) -> bool:
        return self.parity.matched == self.parity.records


def compare(records: list[str], expected: list[str], got: list[str], python_error: str | None = None) -> Comparison:
    failures: list[Failure] = []
    mismatches: list[Mismatch] = []
    matched = 0
    for index, record in enumerate(records):
        number = index + 1
        exp_fields = parse_line(expected[index]) if index < len(expected) else {}
        if python_error is not None:
            got_fields = {name: f'ERROR: {python_error}' for name in exp_fields} or {'_': f'ERROR: {python_error}'}
        else:
            got_fields = parse_line(got[index]) if index < len(got) else {}
        ok = True
        for name in dict.fromkeys([*exp_fields, *got_fields]):
            exp_value = exp_fields.get(name, '(missing)')
            got_value = got_fields.get(name, '(missing)')
            if not same_value(exp_value, got_value):
                ok = False
                mismatches.append(Mismatch(number, name, record, exp_value, got_value))
                if len(failures) < MAX_REPORTED:
                    failures.append(Failure(record=number, field=name, expected=exp_value, got=got_value))
        if ok:
            matched += 1
    return Comparison(Parity(records=len(records), matched=matched, failures=failures), mismatches)
