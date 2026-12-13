"""Reference port of EMICALC, written by hand. Used by tests and the offline fake."""

from decimal import Decimal

import cobol_decimal as cd


def run(records):
    out = []
    for r in records:
        loan = r[0:7]
        principal = cd.parse_display(r[7:16], 9, 2)
        rate = cd.parse_display(r[16:20], 4, 2)
        months = int(r[20:23]) or 1  # a term of 0 is treated as 1
        if rate == 0:
            emi = cd.compute(principal / months, 2, rounded=True, int_digits=7)
        else:
            monthly = cd.compute(rate / 1200, 8, int_digits=1)
            factor = Decimal(1)
            for _ in range(months):  # truncated to 8 decimals every month, like COBOL
                factor = cd.compute(factor * (1 + monthly), 8, int_digits=4)
            emi = cd.compute(principal * monthly * factor / (factor - 1), 2, rounded=True, int_digits=7)
        total = cd.compute(emi * months, 2, int_digits=9)
        interest = cd.compute(total - principal, 2, int_digits=9)
        out.append(
            f'LOAN={loan};EMI={cd.format_edited(emi, "Z(6)9.99")}'
            f';TOTAL={cd.format_edited(total, "Z(8)9.99")};INTEREST={cd.format_edited(interest, "-(9)9.99")}'
        )
    return out
