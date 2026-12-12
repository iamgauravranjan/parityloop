"""Reference port of ODFEE, written by hand. Used by tests and the offline fake."""

from decimal import Decimal

import cobol_decimal as cd


def run(records):
    out = []
    for r in records:
        account = r[0:7]
        balance = cd.parse_display(r[7:17], 9, 2, signed=True)  # SIGN LEADING SEPARATE
        tier = r[17:18]
        fee = Decimal(0)
        if balance < 0:
            overdraft = cd.move(-balance, 7, 2, signed=False)
            if tier == 'B':
                fee = cd.compute(25 + overdraft * Decimal('0.015'), 2, rounded=True, int_digits=5)
            elif tier == 'P':
                if overdraft > 500:
                    fee = Decimal(10)
            else:
                fee = Decimal(35)
            if fee > 75:
                fee = Decimal(75)
        new_balance = cd.compute(balance - fee, 2, int_digits=7)  # high digits drop, like COBOL
        out.append(
            f'ACCOUNT={account};FEE={cd.format_edited(fee, "Z(4)9.99")}'
            f';BALANCE={cd.format_edited(new_balance, "-(7)9.99")}'
        )
    return out
