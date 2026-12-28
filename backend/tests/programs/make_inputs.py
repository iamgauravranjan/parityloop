"""Writes input.txt for the unseen test programs. Deterministic; all data is made up.

Run from backend/:  python tests/programs/make_inputs.py
"""

import random
from pathlib import Path

HERE = Path(__file__).parent
COUNT = 120
OVERPUNCH = 'pqrstuvwxy'  # GnuCOBOL: a negative number has its last digit 0-9 written as p-y


def n(value: int, width: int) -> str:
    return str(value).zfill(width)


def signed(value: int, width: int) -> str:
    text = n(abs(value), width)
    return text[:-1] + OVERPUNCH[int(text[-1])] if value < 0 else text


def goldloan(rng):
    edges = [
        (34722, 24, 720000, 25000000),  # value just under 2.5 lakh
        (34723, 24, 720000, 25000000),
        (69444, 24, 720000, 1000),
        (69445, 24, 720000, 99999999),
        (10001, 22, 654321, 100),  # pure weight truncated to 3 decimals
        (10000, 21, 650000, 100),  # purity not accepted
        (9999999, 24, 9999999, 100),  # value does not fit: SIZE ERROR
        (0, 24, 720000, 0),
    ]
    more = [
        (
            rng.randint(1000, 200000),
            rng.choice([18, 20, 22, 22, 24, 23]),
            rng.randint(500000, 800000),
            rng.randint(0, 99999999),
        )
        for _ in range(COUNT - len(edges))
    ]
    return [f'GL{n(i, 4)}{n(w, 7)}{p}{n(r, 7)}{n(a, 9)}' for i, (w, p, r, a) in enumerate(edges + more)]


def prepay(rng):
    edges = [
        ('V', 12, 1000010, 0),  # 5% is 500.005: rounds to 500.01
        ('V', 13, 1000010, 0),
        ('V', 60, 1000010, 0),
        ('V', 61, 1000010, 0),
        ('F', 5, 99999999, 0),  # type F: no charge
        ('F', 5, 100, -5050),  # negative total prints CR
        ('V', 0, 100000, -9999999),
        ('V', 6, 999999999, 9999999),
    ]
    more = [
        (
            rng.choice('VVVF'),
            rng.randint(0, 90),
            rng.randint(0, 99999999),
            rng.choice([0, rng.randint(-200000, 200000)]),
        )
        for _ in range(COUNT - len(edges))
    ]
    return [f'PREP{n(i, 4)}{t}{n(m, 3)}{n(a, 10)}{signed(d, 7)}' for i, (t, m, a, d) in enumerate(edges + more)]


def locker(rng):
    edges = [
        ('S', 'R', 0, 12),
        ('S', 'U', 1, 13),
        ('M', 'R', 12, 16),
        ('M', 'M', 24, 17),
        ('L', 'R', 98, 999),
        ('X', 'U', 3, 0),
    ]
    more = [
        (rng.choice('SSMMLX'), rng.choice('RUM'), rng.choice([0, 0, rng.randint(1, 36)]), rng.randint(0, 40))
        for _ in range(COUNT - len(edges))
    ]
    return [f'LK{n(i, 3)}{s}{a}{n(m, 2)}{n(v, 3)}' for i, (s, a, m, v) in enumerate(edges + more)]


def sweep(rng):
    rows = []
    account = 0
    while len(rows) < COUNT:
        account += 1
        day = rng.randint(1, 5)
        for _ in range(rng.randint(2, 8)):
            kind = rng.choice('CCDDDX')
            rows.append(f'AC{n(account, 4)}{n(day, 2)}{kind}{n(rng.randint(1, 5000000), 8)}')
            day = min(31, day + rng.randint(0, 7))
    return rows[:COUNT]


MAKERS = (goldloan, prepay, locker, sweep)


def main():
    for make in MAKERS:
        rows = make(random.Random(f'parityloop-new-{make.__name__}'))
        assert len({len(r) for r in rows}) == 1, make.__name__
        (HERE / make.__name__ / 'input.txt').write_text('\n'.join(rows) + '\n', encoding='utf-8', newline='\n')
        print(f'{make.__name__}: {len(rows)} records, {len(rows[0])} characters wide')


if __name__ == '__main__':
    main()
