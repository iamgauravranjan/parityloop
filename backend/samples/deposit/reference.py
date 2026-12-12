"""Reference port of FDPENAL, written by hand. Used by tests and the offline fake."""

from decimal import Decimal

import cobol_decimal as cd


def run(records):
    out = []
    for r in records:
        deposit = r[0:7]
        amount = cd.parse_display(r[7:16], 9, 2)
        rate = cd.parse_display(r[16:21], 5, 4)
        days = int(r[21:25])
        term = int(r[25:29])
        earned = cd.compute(amount * rate * days / 365, 2, int_digits=7)
        penalty = Decimal(0)
        if days < term:
            penalty = cd.compute(earned / 4, 2, rounded=True, int_digits=7)
        payout = cd.compute(amount + earned - penalty, 2, int_digits=8)
        months, left = divmod(days, 30)
        out.append(
            f'DEPOSIT={deposit};EARNED={cd.format_edited(earned, "Z(6)9.99")}'
            f';PENALTY={cd.format_edited(penalty, "Z(6)9.99")};PAYOUT={cd.format_edited(payout, "Z(7)9.99")}'
            f';MONTHS={cd.format_edited(months, "ZZ9")};DAYS={cd.format_edited(left, "Z9")}'
        )
    return out
