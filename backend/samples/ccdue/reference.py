"""Reference port of CCMINDUE, written by hand. Used by tests and the offline fake."""

from decimal import Decimal

import cobol_decimal as cd


def run(records):
    out = []
    for r in records:
        card = r[0:7]
        outstanding = cd.parse_display(r[7:17], 9, 2, signed=True)  # SIGN LEADING SEPARATE
        paid = cd.parse_display(r[17:26], 9, 2)
        days_late = int(r[26:29])
        min_due = fee = gst = Decimal(0)
        if outstanding > 0:
            min_due = cd.compute(outstanding * 5 / 100, 2, rounded=True, int_digits=7)
            if min_due < 200:
                min_due = Decimal(200)
            if min_due > outstanding:
                min_due = outstanding
            if days_late > 0 and paid < min_due:
                if outstanding <= 500:
                    fee = Decimal(0)
                elif outstanding <= 5000:
                    fee = Decimal(500)
                elif outstanding <= 10000:
                    fee = Decimal(750)
                elif outstanding <= 25000:
                    fee = Decimal(950)
                else:
                    fee = Decimal(1100)
                gst = cd.compute(fee * 18 / 100, 2, rounded=True, int_digits=4)
        out.append(
            f'CARD={card};MIN-DUE={cd.format_edited(min_due, "Z(6)9.99")}'
            f';LATE-FEE={cd.format_edited(fee, "Z(3)9.99")};GST={cd.format_edited(gst, "Z(3)9.99")}'
        )
    return out
