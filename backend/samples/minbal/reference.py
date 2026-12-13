"""Reference port of MINBAL, written by hand. Used by tests and the offline fake."""

from decimal import Decimal

import cobol_decimal as cd

AREAS = {'M': (10000, 600), 'U': (5000, 300)}


def run(records):
    out = []
    for r in records:
        account = r[0:7]
        amb = cd.parse_display(r[7:16], 9, 2)
        required, cap = AREAS.get(r[16:17], (1000, 150))
        shortfall = fee = gst = Decimal(0)
        if amb < required:
            shortfall = cd.compute(required - amb, 2, int_digits=5)
            fee = cd.compute(shortfall * 6 / 100, 2, rounded=True, int_digits=3)
            if fee > cap:
                fee = Decimal(cap)
            gst = cd.compute(fee * 18 / 100, 2, rounded=True, int_digits=3)
        out.append(
            f'ACCOUNT={account};SHORTFALL={cd.format_edited(shortfall, "Z(4)9.99")}'
            f';FEE={cd.format_edited(fee, "Z(2)9.99")};GST={cd.format_edited(gst, "Z(2)9.99")}'
        )
    return out
