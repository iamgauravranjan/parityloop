"""Writes the synthetic input.txt for each sample.

Run from backend/:  python samples/make_inputs.py
Deterministic: the same seed gives the same files. All data is made up.
Each maker starts with hand-picked edge cases, then fills up with random records.
"""

from __future__ import annotations

import random
from pathlib import Path

HERE = Path(__file__).parent
COUNT = 150


def num(value: int, width: int) -> str:
    return str(value).zfill(width)


def ident(prefix: str, n: int) -> str:
    return f'{prefix}{n:04d}'


def signed_sep(paise: int) -> str:
    """S9(7)V99 SIGN LEADING SEPARATE: sign then 9 digits."""
    return ('-' if paise < 0 else '+') + num(abs(paise), 9)


def overpunched(paise: int, width: int) -> str:
    """S9(n)V99 with the sign in the last digit, the way GnuCOBOL stores it: 'p' to 'y' for -0 to -9."""
    digits = num(abs(paise), width)
    return digits[:-1] + chr(ord('p') + int(digits[-1])) if paise < 0 else digits


def emi(rng: random.Random) -> list[str]:
    # principal in paise, annual rate x100 (10.50% -> 1050), months
    edges = [
        (100000000, 1050, 240),  # 10 lakh at 10.5% for 20 years
        (50000000, 0, 12),  # interest-free: EMI is principal / months, rounded
        (50000000, 0, 7),
        (100000, 1200, 0),  # term 0 is treated as 1
        (499999999, 2400, 360),  # biggest principal, highest rate, longest term
        (1, 1, 1),
        (2500000, 899, 36),
    ]
    rows = []
    for n in range(COUNT):
        p, r, m = (
            edges[n]
            if n < len(edges)
            else (rng.randint(1000000, 500000000), rng.choice([0, rng.randint(650, 2400)]), rng.randint(1, 360))
        )
        rows.append(ident('EMI', n) + num(p, 9) + num(r, 4) + num(m, 3))
    return rows


def ccdue(rng: random.Random) -> list[str]:
    # outstanding (signed paise), paid (paise), days late
    edges = [
        (0, 0, 10),  # nothing due
        (-150000, 0, 5),  # credit balance: nothing due
        (15000, 0, 3),  # outstanding below the 200 minimum: min due is the outstanding
        (400000, 20000, 0),  # paid on time
        (50000, 0, 4),  # exactly 500: no late fee
        (50001, 0, 4),  # 500.01: first slab
        (500000, 0, 1),  # exactly 5,000
        (1000000, 0, 1),  # exactly 10,000
        (2500000, 0, 1),  # exactly 25,000
        (2500001, 0, 1),
        (123457, 6172, 2),  # 5% is 61.7285: rounds to 61.73, then the 200 floor
        (999999999, 4999999, 30),  # paid 1 paisa less than the minimum due
        (999999999, 5000000, 30),
    ]
    rows = []
    for n in range(COUNT):
        if n < len(edges):
            o, p, d = edges[n]
        else:
            o = rng.choice([1, 1, 1, -1]) * rng.randint(0, 20000000)
            due = max(o * 5 // 100, 20000)
            p = rng.choice([0, due, max(due - 1, 0), rng.randint(0, 2 * due)])
            d = rng.choice([0, 0, rng.randint(1, 90)])
        rows.append(ident('CRD', n) + signed_sep(o) + num(p, 9) + num(d, 3))
    return rows


def rd(rng: random.Random) -> list[str]:
    # instalment (paise), annual rate x100, months
    edges = [
        (500000, 700, 12),  # 5,000 a month for a year at 7%
        (100, 650, 1),
        (9999999, 1200, 120),  # biggest instalment, 10 years
        (250000, 0, 24),  # 0% rate
        (100000, 725, 0),  # no months
        (333333, 711, 17),  # broken last quarter: 2 months of simple interest
    ]
    rows = []
    for n in range(COUNT):
        i, r, m = (
            edges[n]
            if n < len(edges)
            else (
                rng.randint(50000, 9999999),
                rng.randint(500, 900),
                rng.choice([6, 12, 24, 36, 60, rng.randint(1, 120)]),
            )
        )
        rows.append(ident('RDA', n) + num(i, 7) + num(r, 4) + num(m, 3))
    return rows


def atm(rng: random.Random) -> list[str]:
    # balance (paise), amount (paise), withdrawals this month incl. this one, other bank, metro
    edges = [
        (1000000, 500000, 5, 'N', 'Y'),  # 5th at our ATM: still free
        (1000000, 500000, 6, 'N', 'Y'),  # 6th: charged
        (1000000, 500000, 3, 'Y', 'Y'),  # other bank metro: 3rd is free
        (1000000, 500000, 4, 'Y', 'Y'),  # 4th is charged
        (1000000, 500000, 4, 'Y', 'N'),  # non-metro: 5 free
        (1000000, 1000000, 9, 'Y', 'Y'),  # exactly the balance
        (1000000, 1000001, 1, 'N', 'N'),  # 1 paisa short: declined
        (1000, 200000, 2, 'Y', 'Y'),  # decline fee pushes the balance negative
    ]
    rows = []
    for n in range(COUNT):
        if n < len(edges):
            b, a, c, o, m = edges[n]
        else:
            b = rng.randint(0, 20000000)
            a = rng.choice([1000000, 500000, 200000, rng.randint(10000, 2500000)])
            c, o, m = rng.randint(1, 12), rng.choice('YN'), rng.choice('YN')
        rows.append(ident('ATM', n) + num(b, 9) + num(a, 7) + num(c, 2) + o + m)
    return rows


def cheque(rng: random.Random) -> list[str]:
    # amount (paise), balance (paise), reason F/S/T, earlier returns this year
    edges = [
        (10000000, 5000000, 'F', 0),  # 0.25% of 1 lakh = 250: the 350 floor applies
        (20000000, 0, 'F', 0),  # 2 lakh: 500
        (30000000, 0, 'F', 0),  # 3 lakh: 750, exactly the cap
        (30000400, 0, 'F', 0),  # 750.01: capped
        (14000200, 100000, 'F', 1),  # 350.005: ROUNDED to 350.01
        (14000200, 100000, 'F', 2),  # third return: plus 250
        (999999999, 0, 'F', 5),  # 24,999.99 loses its high digit before the cap
        (500000, 500000, 'S', 0),
        (500000, 500000, 'T', 3),  # technical return: the bank's fault, no charge
    ]
    rows = []
    for n in range(COUNT):
        if n < len(edges):
            a, b, r, c = edges[n]
        else:
            a = rng.choice([rng.randint(100000, 40000000), rng.randint(0, 999999999)])
            b, r, c = rng.randint(0, 99999999), rng.choice('FFFST'), rng.randint(0, 6)
        rows.append(ident('CHQ', n) + num(a, 9) + num(b, 9) + r + num(c, 2))
    return rows


def minbal(rng: random.Random) -> list[str]:
    edges = [
        (1000000, 'M'),  # exactly 10,000 in metro: no charge
        (999999, 'M'),  # 1 paisa short
        (0, 'M'),  # empty account: 600, the metro cap
        (0, 'U'),
        (0, 'R'),
        (499992, 'U'),  # shortfall 0.08: 6% is 0.0048, rounds to 0.00
        (499991, 'U'),  # shortfall 0.09: 0.0054 rounds to 0.01
        (123456789, 'R'),
    ]
    rows = []
    for n in range(COUNT):
        b, a = (
            edges[n]
            if n < len(edges)
            else (rng.choice([rng.randint(0, 1200000), rng.randint(0, 50000000)]), rng.choice('MMUR'))
        )
        rows.append(ident('SAV', n) + num(b, 9) + a)
    return rows


def tds(rng: random.Random) -> list[str]:
    # deposit (paise), annual rate x10000 (7.25% -> 0725), senior, PAN on file
    edges = [
        (55172500, 725, 'N', 'Y'),  # quarterly interest 10,000.02: just over the limit
        (55172000, 725, 'N', 'Y'),  # 9,999.93: just under
        (68965600, 725, 'Y', 'Y'),  # 12,500.02 for a senior: over their limit
        (68965600, 725, 'N', 'N'),  # same deposit, no PAN: 20%
        (65840000, 750, 'N', 'Y'),  # TDS 1,234.50 rounds to 1,235 rupees
        (999999999, 9999, 'N', 'N'),
        (0, 725, 'N', 'Y'),
        (100000, 1, 'Y', 'N'),
        (80000000, 650, 'N', 'Y'),  # TDS 1,300.00 exactly
    ]
    rows = []
    for n in range(200):
        d, r, s, p = (
            edges[n]
            if n < len(edges)
            else (
                rng.choice([rng.randint(1000000, 50000000), rng.randint(50000000, 300000000)]),
                rng.randint(550, 850),
                rng.choice('NNY'),
                rng.choice('YYYN'),
            )
        )
        rows.append(ident('FDA', n) + num(d, 9) + num(r, 5) + s + p)
    return rows


def cardint(rng: random.Random) -> list[str]:
    """Several balances per account, in account order: kind, category, balance, group rate or None, default rate."""
    edges = [
        [('01', 1, 100000, 1500, 1500)],  # 1,000.00 at 15%: 12.50
        [('01', 1, 100079, 1500, 1500), ('01', 2, -25050, 2500, 1500)],  # 12.509... is cut to 12.50; a credit balance
        [('01', 1, 99999, None, 1899)],  # no rate for this group: the default applies
        [('07', 1, 500000, 0, 1500), ('01', 3, 1, 2500, 1500)],  # 0% group rate; 1 paisa earns 0.00
        [('01', 1, 0, 1500, 1500)],
    ]
    rows = []
    account = 0
    while len(rows) < COUNT:
        if account < len(edges):
            balances = edges[account]
        else:
            balances = [
                (
                    rng.choice(['01', '01', '02', '07']),
                    category,
                    rng.choice([1, 1, 1, 1, -1]) * rng.randint(100, 50000000),
                    rng.choice([1500, 2500, 0, None, rng.randint(1200, 4200)]),
                    1500,
                )
                for category in range(1, rng.randint(1, 4) + 1)
            ]
        account += 1
        current = rng.choice([1, 1, 1, -1]) * rng.randint(0, 80000000)
        for kind, category, balance, rate, default in balances:
            rows.append(
                num(account, 11)
                + kind
                + num(category, 4)
                + overpunched(balance, 11)
                + overpunched(current, 12)
                + ('N' if rate is None else 'Y')
                + num(rate or 0, 6)
                + num(default, 6)
            )
    return rows[:COUNT]


MAKERS = {
    'cardint': cardint,
    'emi': emi,
    'ccdue': ccdue,
    'rd': rd,
    'atm': atm,
    'cheque': cheque,
    'minbal': minbal,
    'tds': tds,
}


def main() -> None:
    for name, make in MAKERS.items():
        rows = make(random.Random(f'parityloop-{name}'))
        assert len({len(r) for r in rows}) == 1, name
        (HERE / name / 'input.txt').write_text('\n'.join(rows) + '\n', encoding='utf-8', newline='\n')
        print(f'{name}: {len(rows)} records, {len(rows[0])} characters wide')


if __name__ == '__main__':
    main()
