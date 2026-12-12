"""Writes the synthetic input.txt for each sample (not `interest`, whose input is fixed).

Run from backend/:  python samples/make_inputs.py
Deterministic: the same seed gives the same files. All data is made up.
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


def signed_sep(cents: int) -> str:
    """S9(7)V99 SIGN LEADING SEPARATE: sign then 9 digits."""
    return ('-' if cents < 0 else '+') + num(abs(cents), 9)


def overdraft(rng: random.Random) -> list[str]:
    edges = [0, -1, -50000, -50001, -333333, -9999999, -999999999, 100, 999999999, -66667, -3333334]
    rows = []
    for n in range(COUNT):
        cents = edges[n] if n < len(edges) else rng.choice([-1, 1, -1]) * rng.randint(0, 600000)
        tier = 'BPS'[n % 3]
        rows.append(ident('ODA', n) + signed_sep(cents) + tier)
    return rows


def compound(rng: random.Random) -> list[str]:
    edges = [(0, 500, 12), (100, 1, 1), (99999999, 1200, 120), (1, 9999, 0), (50, 500, 360), (12345678, 425, 60)]
    rows = []
    for n in range(COUNT):
        p, r, m = edges[n] if n < len(edges) else (rng.randint(0, 50000000), rng.randint(0, 1200), rng.randint(0, 120))
        rows.append(ident('CMP', n) + num(p, 9) + num(r, 5) + num(m, 3))
    return rows


def loan(rng: random.Random) -> list[str]:
    edges = [(100000, 1000, 0), (100, 0, 7), (999999999, 9999, 360), (1, 1, 3), (1000000, 875, 36), (333333, 333, 9)]
    rows = []
    for n in range(COUNT):
        p, r, t = edges[n] if n < len(edges) else (rng.randint(0, 99999999), rng.randint(0, 1800), rng.randint(1, 360))
        rows.append(ident('LON', n) + num(p, 9) + num(r, 5) + num(t, 3))
    return rows


def deposit(rng: random.Random) -> list[str]:
    edges = [
        (100000, 700, 0, 365),
        (100000, 700, 365, 365),
        (999999999, 9999, 9999, 9999),
        (1, 1, 1, 2),
        (5000000, 650, 29, 30),
    ]
    rows = []
    for n in range(COUNT):
        a, r, d, t = (
            edges[n]
            if n < len(edges)
            else (
                rng.randint(0, 99999999),
                rng.randint(0, 900),
                rng.randint(0, 1825),
                rng.choice([90, 180, 365, 730, 1095]),
            )
        )
        rows.append(ident('FDP', n) + num(a, 9) + num(r, 5) + num(d, 4) + num(t, 4))
    return rows


def fx(rng: random.Random) -> list[str]:
    edges = [
        (100, 1000000, 150),  # 1.00 at rate 1: fee hits the 1.00 minimum
        (50, 1000000, 150),  # 0.50 converted, fee 1.00, negative net
        (0, 83250000, 150),
        (999999999, 999999999, 9999),  # overflow
        (12012012, 83250000, 150),  # 9,999,999.99: largest that fits
        (12012013, 83250000, 150),  # 10,000,000.07: ON SIZE ERROR
        (999999, 1, 0),
    ]
    rows = []
    for n in range(COUNT):
        a, r, f = (
            edges[n]
            if n < len(edges)
            else (
                rng.randint(0, 99999999),
                rng.choice([rng.randint(1, 2000000), rng.randint(50000000, 160000000)]),
                rng.randint(0, 400),
            )
        )
        rows.append(ident('TXN', n) + num(a, 9) + num(r, 9) + num(f, 4))
    return rows


def tiered(rng: random.Random) -> list[str]:
    edges = [0, 1, 1000000, 1000001, 10000000, 10000001, 999999999, 4363637, 43636364]
    rows = []
    for n in range(COUNT):
        cents = (
            edges[n]
            if n < len(edges)
            else rng.choice([rng.randint(0, 1000000), rng.randint(0, 10000000), rng.randint(0, 999999999)])
        )
        rows.append(ident('TIR', n) + num(cents, 9))
    return rows


MAKERS = {'overdraft': overdraft, 'compound': compound, 'loan': loan, 'deposit': deposit, 'fx': fx, 'tiered': tiered}


def main() -> None:
    for name, make in MAKERS.items():
        rows = make(random.Random(f'parityloop-{name}'))
        assert len({len(r) for r in rows}) == 1, name
        (HERE / name / 'input.txt').write_text('\n'.join(rows) + '\n', encoding='utf-8', newline='\n')
        print(f'{name}: {len(rows)} records, {len(rows[0])} characters wide')


if __name__ == '__main__':
    main()
