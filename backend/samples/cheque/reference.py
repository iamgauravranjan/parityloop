"""Reference port of CHQBOUNCE, written by hand. Used by tests and the offline fake."""

from decimal import Decimal

import cobol_decimal as cd


def run(records):
    out = []
    for r in records:
        cheque = r[0:7]
        amount = cd.parse_display(r[7:16], 9, 2)
        balance = cd.parse_display(r[16:25], 9, 2)
        reason = r[25:26]
        returns = int(r[26:28])
        if reason == 'F':
            # PIC 9(4)V99: a penalty of 10,000 or more loses its high digit before the cap
            penalty = cd.compute(amount * 25 / 10000, 2, rounded=True, int_digits=4)
            if penalty < 350:
                penalty = Decimal(350)
            if penalty > 750:
                penalty = Decimal(750)
            if returns >= 2:  # this is the third return or later
                penalty += 250
        elif reason == 'S':
            penalty = Decimal(150)
        else:
            penalty = Decimal(0)
        gst = cd.compute(penalty * 18 / 100, 2, rounded=True, int_digits=4)
        new_balance = cd.compute(balance - penalty - gst, 2, int_digits=7)
        out.append(
            f'CHEQUE={cheque};PENALTY={cd.format_edited(penalty, "Z(3)9.99")}'
            f';GST={cd.format_edited(gst, "Z(3)9.99")};BALANCE={cd.format_edited(new_balance, "-(7)9.99")}'
        )
    return out
