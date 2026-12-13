"""Reference port of TDSINT, written by hand. Used by tests and the offline fake."""

import cobol_decimal as cd


def run(records):
    out = []
    for r in records:
        account = r[0:7]
        deposit = cd.parse_display(r[7:16], 9, 2)
        rate = cd.parse_display(r[16:21], 5, 4)
        senior, pan = r[21:22], r[22:23]
        interest = cd.compute(deposit * rate / 4, 2, rounded=True, int_digits=7)
        limit = 12500 if senior == 'Y' else 10000
        pct = 10 if pan == 'Y' else 20
        tds = cd.compute(0, 0)
        if interest > limit:
            tds_paise = cd.compute(interest * pct / 100, 2, rounded=True, int_digits=7)
            tds = cd.compute(tds_paise, 0, rounded=True, int_digits=7)  # rounded twice: paisa, then rupee
        net = cd.compute(interest - tds, 2, int_digits=7)
        out.append(
            f'ACCOUNT={account};INTEREST={cd.format_edited(interest, "Z(6)9.99")}'
            f';TDS={cd.format_edited(tds, "Z(6)9")};NET={cd.format_edited(net, "Z(6)9.99")}'
        )
    return out
