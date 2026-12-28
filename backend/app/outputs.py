"""What each program printed for each input record, side by side, for the Outputs panel.

Uses parity.compare() itself, so a record is marked as matching exactly when parity counted it.
"""

from __future__ import annotations

from .models import RecordOutput, RunOutputs
from .parity import Comparison, compare
from .runners.port import PortRun


def _differing(comparison: Comparison) -> dict[int, list[str]]:
    fields: dict[int, list[str]] = {}
    for m in comparison.mismatches:
        fields.setdefault(m.record, []).append(m.field)
    return fields


def build_outputs(
    records: list[str], cobol: list[str], python: list[str], python_error: str | None, java: PortRun | None = None
) -> RunOutputs:
    comparison = compare(records, cobol, python, python_error)
    differing = _differing(comparison)
    java_comparison = compare(records, cobol, java.lines, java.error) if java else None
    java_differing = _differing(java_comparison) if java_comparison else {}
    java_lines = java.lines if java and java.error is None else []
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
                java=java_lines[index] if index < len(java_lines) else None,
                java_match=number not in java_differing if java else None,
                java_diff_fields=java_differing.get(number, []) if java else None,
            )
        )
    return RunOutputs(
        records=len(records),
        matched=comparison.parity.matched,
        python_error=python_error,
        java_matched=java_comparison.parity.matched if java_comparison else None,
        java_error=java.error if java else None,
        rows=rows,
    )
