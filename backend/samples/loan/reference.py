"""Reference port of LOANEMI, written by hand. Used by tests and the offline fake."""

import cobol_decimal as cd


def run(records):
    out = []
    for r in records:
        loan = r[0:7]
        principal = cd.parse_display(r[7:16], 9, 2)
        rate = cd.parse_display(r[16:21], 5, 4)
        term = int(r[21:24]) or 1  # a term of 0 is treated as 1
        interest = cd.compute(principal * rate * term / 12, 2, int_digits=7)  # truncated, high digits drop
        total = cd.compute(principal + interest, 2, int_digits=8)
        instalment = cd.compute(total / term, 2, rounded=True, int_digits=7)
        last = cd.compute(total - instalment * (term - 1), 2, int_digits=7)
        out.append(
            f'LOAN={loan};INSTALMENT={cd.format_edited(instalment, "Z(6)9.99")}'
            f';LAST={cd.format_edited(last, "-(7)9.99")};INTEREST={cd.format_edited(interest, "Z(6)9.99")}'
        )
    return out
