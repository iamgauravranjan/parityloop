"""Reference port of CARDINT (adapted from AWS CardDemo CBACT04C, Apache-2.0), written by hand.

Used by tests and the offline fake. As in the COBOL, an account is updated only when the next
account starts, so the last account in the file is never updated.
"""

from decimal import Decimal

import cobol_decimal as cd


def run(records):
    out = []
    last_account = None
    total = balance = Decimal(0)
    for r in records:
        account = r[0:11]
        amount = cd.parse_display(r[17:28], 11, 2, signed=True)
        updated, updated_balance = 'NONE'.ljust(11), Decimal(0)
        if account != last_account:
            if last_account is not None:
                balance = cd.compute(balance + total, 2, int_digits=10)
                updated, updated_balance = last_account, balance
            total = Decimal(0)
            last_account = account
            balance = cd.parse_display(r[28:40], 12, 2, signed=True)
        rate = cd.parse_display(r[41:47] if r[40] == 'Y' else r[47:53], 6, 2)
        interest = Decimal(0)
        if rate != 0:
            interest = cd.compute(amount * rate / 1200, 2, int_digits=9)
            total = cd.compute(total + interest, 2, int_digits=9)
        out.append(
            f'ACCT={account};CATEGORY={r[11:13]}-{r[13:17]}'
            f';INTEREST={cd.format_edited(interest, "-(9)9.99")}'
            f';ACCT-INTEREST={cd.format_edited(total, "-(9)9.99")}'
            f';UPDATED-ACCT={updated};UPDATED-BALANCE={cd.format_edited(updated_balance, "-(10)9.99")}'
        )
    return out
