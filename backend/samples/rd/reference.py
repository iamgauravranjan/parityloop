"""Reference port of RDMATURE, written by hand. Used by tests and the offline fake."""

from decimal import Decimal

import cobol_decimal as cd


def run(records):
    out = []
    for r in records:
        rd = r[0:7]
        instalment = cd.parse_display(r[7:14], 7, 2)
        rate = cd.parse_display(r[14:18], 4, 2)
        months = int(r[18:21])
        balance = deposited = interest = Decimal(0)
        quarter = 0
        for _ in range(months):
            balance = cd.compute(balance + instalment, 2, int_digits=9)
            deposited = cd.compute(deposited + instalment, 2, int_digits=9)
            quarter += 1
            if quarter == 3:
                q_int = cd.compute(balance * rate / 400, 2, rounded=True, int_digits=7)
                balance = cd.compute(balance + q_int, 2, int_digits=9)
                interest = cd.compute(interest + q_int, 2, int_digits=9)
                quarter = 0
        if quarter > 0:  # broken quarter: simple interest, truncated
            q_int = cd.compute(balance * rate * quarter / 1200, 2, int_digits=7)
            balance = cd.compute(balance + q_int, 2, int_digits=9)
            interest = cd.compute(interest + q_int, 2, int_digits=9)
        out.append(
            f'RD={rd};DEPOSITED={cd.format_edited(deposited, "Z(8)9.99")}'
            f';INTEREST={cd.format_edited(interest, "Z(8)9.99")};MATURITY={cd.format_edited(balance, "Z(8)9.99")}'
        )
    return out
