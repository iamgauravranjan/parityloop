"""What it would have cost to ship the first, unrepaired Python: exact Decimal, uploaded records only.

A money field is an output the COBOL prints with two decimals. One mistake often shows up in several
fields (interest, then net amount), so each record counts once, with its largest difference.
"""

from __future__ import annotations

import re
from decimal import Decimal

from .models import FieldImpact, MoneyImpact, WorstRecord
from .parity import Comparison, as_decimal

_MONEY = re.compile(r'\.\d\d(?!\d)')


def money_impact(first: Comparison, records: list[str]) -> MoneyImpact:
    # Shrunk copies of failing records are for repair; only the uploaded records count here.
    wrong = [m for m in first.mismatches if m.input_record == records[m.record - 1]]
    worst: dict[int, WorstRecord] = {}
    amounts: dict[int, Decimal] = {}
    fields: dict[str, list[Decimal]] = {}
    for m in wrong:
        expected, got = as_decimal(m.expected), as_decimal(m.got)
        if got is None or expected is None or not _MONEY.search(m.expected):
            continue
        difference = abs(expected - got)
        fields.setdefault(m.field, []).append(difference)
        if difference > amounts.get(m.record, Decimal(0)):
            amounts[m.record] = difference
            worst[m.record] = WorstRecord(
                record=m.record, field=m.field, cobol=m.expected, python=m.got, difference=f'{difference:f}'
            )
    wrong_records = first.parity.records - first.parity.matched
    largest = max(amounts, key=lambda n: (amounts[n], -n), default=None)
    return MoneyImpact(
        records=first.parity.records,
        wrong_records=wrong_records,
        total=f'{sum(amounts.values(), Decimal("0.00")):f}',
        largest=worst[largest] if largest is not None else None,
        fields=[FieldImpact(field=n, records=len(d), total=f'{sum(d, Decimal("0.00")):f}') for n, d in fields.items()],
        unreadable_records=wrong_records - len(amounts),
    )
