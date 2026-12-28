"""What each program printed for each input record, side by side, for the Outputs panel.

Uses parity.compare() itself, so a record is marked as matching exactly when parity counted it.
"""

from __future__ import annotations

from .models import RecordOutput, RunOutputs
from .parity import compare


def build_outputs(records: list[str], cobol: list[str], python: list[str], python_error: str | None) -> RunOutputs:
    comparison = compare(records, cobol, python, python_error)
    differing: dict[int, list[str]] = {}
    for m in comparison.mismatches:
        differing.setdefault(m.record, []).append(m.field)
    rows = []
    for index, record in enumerate(records):
        number = index + 1
        rows.append(
            RecordOutput(
                record=number,
                input=record,
                cobol=cobol[index] if index < len(cobol) else None,
                python=python[index] if python_error is None and index < len(python) else None,
                match=number not in differing,
                diff_fields=differing.get(number, []),
            )
        )
    return RunOutputs(records=len(records), matched=comparison.parity.matched, python_error=python_error, rows=rows)
