"""Reference port of ATMFEE, written by hand. Used by tests and the offline fake."""

from decimal import Decimal

import cobol_decimal as cd


def run(records):
    out = []
    for r in records:
        account = r[0:7]
        balance = cd.parse_display(r[7:16], 9, 2)
        amount = cd.parse_display(r[16:23], 7, 2)
        count = int(r[23:25])
        other_bank, metro = r[25:26], r[26:27]
        free = 3 if other_bank == 'Y' and metro == 'Y' else 5
        if amount > balance:
            status = 'DECLINED'
            fee = Decimal(25)
            gst = cd.compute(fee * 18 / 100, 2, rounded=True, int_digits=3)
            new_balance = cd.compute(balance - fee - gst, 2, int_digits=7)
        else:
            status = 'PAID'
            fee = Decimal(23) if count > free else Decimal(0)
            gst = cd.compute(fee * 18 / 100, 2, rounded=True, int_digits=3)
            new_balance = cd.compute(balance - amount - fee - gst, 2, int_digits=7)
        out.append(
            f'ACCOUNT={account};STATUS={status:<8}'  # PIC X(8) keeps its trailing spaces
            f';FEE={cd.format_edited(fee, "Z(2)9.99")};GST={cd.format_edited(gst, "Z(2)9.99")}'
            f';BALANCE={cd.format_edited(new_balance, "-(7)9.99")}'
        )
    return out
