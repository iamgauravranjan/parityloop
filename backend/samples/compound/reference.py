"""Reference port of CMPDINT, written by hand. Used by tests and the offline fake."""

from decimal import Decimal

import cobol_decimal as cd


def run(records):
    out = []
    for r in records:
        account = r[0:7]
        balance = cd.move(cd.parse_display(r[7:16], 9, 2), 9, 2)
        rate = cd.parse_display(r[16:21], 5, 4)
        months = int(r[21:24])
        total = Decimal(0)
        for _ in range(months):
            interest = cd.compute(balance * rate / 12, 2, rounded=True, int_digits=7)  # rounded every month
            balance = cd.compute(balance + interest, 2, int_digits=9)
            total = cd.compute(total + interest, 2, int_digits=9)
        out.append(
            f'ACCOUNT={account};BALANCE={cd.format_edited(balance, "Z(8)9.99")}'
            f';INTEREST={cd.format_edited(total, "Z(8)9.99")}'
        )
    return out
