"""Reference port of FXFEE, written by hand. Used by tests and the offline fake."""

from decimal import Decimal

import cobol_decimal as cd


def run(records):
    out = []
    for r in records:
        txn = r[0:7]
        amount = cd.parse_display(r[7:16], 9, 2)
        rate = cd.parse_display(r[16:25], 9, 6)
        fee_pct = cd.parse_display(r[25:29], 4, 3)
        status = 'OK'
        try:
            converted = cd.compute(amount * rate, 2, rounded=True, int_digits=7, on_size_error=True)
        except cd.SizeError:
            status = 'OVERFLOW'
            converted = Decimal(0)
        fee = cd.compute(converted * fee_pct / 100, 2, rounded=True, int_digits=5)
        if fee < 1 and converted > 0:
            fee = Decimal(1)
        net = cd.compute(converted - fee, 2, int_digits=7)
        out.append(
            f'TXN={txn};STATUS={status};CONVERTED={cd.format_edited(converted, "Z(6)9.99")}'
            f';FEE={cd.format_edited(fee, "Z(4)9.99")};NET={cd.format_edited(net, "-(7)9.99")}'
        )
    return out
