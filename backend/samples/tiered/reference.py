"""Reference port of TIERINT, written by hand. Used by tests and the offline fake."""

from decimal import Decimal

import cobol_decimal as cd


def run(records):
    out = []
    for r in records:
        account = r[0:7]
        balance = cd.parse_display(r[7:16], 9, 2)
        slab1 = slab2 = slab3 = Decimal(0)
        if balance > 10000:
            slab1 = Decimal(10000)
            if balance > 100000:
                slab2 = Decimal(90000)
                slab3 = balance - 100000
            else:
                slab2 = balance - 10000
        else:
            slab1 = balance
        i1 = cd.compute(slab1 * Decimal('0.0275') / 12, 4, int_digits=5)  # kept to 4 decimals, truncated
        i2 = cd.compute(slab2 * Decimal('0.0310') / 12, 4, int_digits=5)
        i3 = cd.compute(slab3 * Decimal('0.0340') / 12, 4, int_digits=5)
        total = cd.compute(i1 + i2 + i3, 2, rounded=True, int_digits=5)
        out.append(f'ACCOUNT={account};INTEREST={cd.format_edited(total, "$$$,$$9.99")}')
    return out
