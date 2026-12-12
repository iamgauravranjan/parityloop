"""Reference port of INTCALC, written by hand. Used by tests and the offline fake."""

import cobol_decimal as cd


def run(records):
    out = []
    for r in records:
        account = r[0:7]
        balance = cd.parse_display(r[7:16], 9, 2)
        rate = cd.parse_display(r[16:21], 5, 4)
        interest = cd.compute(balance * rate / 12, 2, rounded=True, int_digits=7)
        out.append(f'ACCOUNT={account};INTEREST={cd.format_edited(interest, "-9(7).99")}')
    return out
