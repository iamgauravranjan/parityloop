"""cobol_decimal checked against plain rules and, when cobc is installed, against GnuCOBOL itself."""

import sys
from decimal import Decimal

import pytest

from app.config import settings
from app.runners.cobol import compile_program, run_program

sys.path.insert(0, str(settings.runtime_dir))
import cobol_decimal as cd  # noqa: E402

needs_cobc = pytest.mark.skipif(not settings.cobc, reason='GnuCOBOL (cobc) is not installed')

VALUES = ['0', '1', '-1', '0.005', '-0.005', '12.345', '-12.345', '1234.5', '-1234.5', '1234567.891', '-98765.4321']
PICS = [
    '-9(7).99',
    'Z(6)9.99',
    '-Z(6)9.99',
    '--,---,--9.99',
    '9(7).99-',
    '9(7).99+',
    '+9(7).99',
    '++++++9.99',
    '$$$,$$9.99',
    'ZZZ,ZZ9.99CR',
    'ZZZ,ZZ9.99DB',
    '9(7)',
    'Z(7)',
    '***,**9.99',
    '9(3).9(4)',
]


def test_floats_are_refused():
    with pytest.raises(TypeError):
        cd.D(0.1)


def test_parse_display():
    assert cd.parse_display('000100000', 9, 2) == Decimal('1000.00')
    assert cd.parse_display('05000', 5, 4) == Decimal('0.5000')
    assert cd.parse_display('-0012345', 7, 2, signed=True) == Decimal('-123.45')
    assert cd.parse_display('0012345-', 7, 2, signed=True) == Decimal('-123.45')
    assert cd.parse_display('001234u', 7, 2, signed=True) == Decimal('-123.45')  # GnuCOBOL overpunch
    assert cd.parse_display('001234N', 7, 2, signed=True) == Decimal('-123.45')  # IBM overpunch
    assert cd.parse_display('001234E', 7, 2, signed=True) == Decimal('123.45')
    with pytest.raises(ValueError):
        cd.parse_display('12A', 3, 0)


def test_compute_rounding_and_size():
    assert cd.compute(Decimal('2.345'), 2, rounded=True) == Decimal('2.35')
    assert cd.compute(Decimal('-2.345'), 2, rounded=True) == Decimal('-2.35')  # half away from zero
    assert cd.compute(Decimal('2.349'), 2) == Decimal('2.34')  # truncate
    assert cd.compute(Decimal('-2.349'), 2) == Decimal('-2.34')
    assert cd.compute(Decimal('12345.6'), 1, int_digits=3) == Decimal('345.6')
    with pytest.raises(cd.SizeError):
        cd.compute(Decimal('12345.6'), 1, int_digits=3, on_size_error=True)


def test_move_drops_sign_for_unsigned():
    assert cd.move(Decimal('-12.345'), 5, 2, signed=False) == Decimal('12.34')
    assert cd.move(Decimal('123456.7'), 3, 1) == Decimal('456.7')


def cobol_program() -> str:
    lines = [
        '       IDENTIFICATION DIVISION.',
        '       PROGRAM-ID. FMTCHK.',
        '       DATA DIVISION.',
        '       WORKING-STORAGE SECTION.',
        '       01 V PIC S9(9)V9(4).',
        '       01 R2 PIC S9(7)V99.',
        '       01 T2 PIC S9(7)V99.',
        '       01 D2 PIC S9(5)V99.',
        '       01 U2 PIC 9(5)V99.',
    ]
    lines += [f'       01 E{i} PIC {pic}.' for i, pic in enumerate(PICS)]
    lines += ['       PROCEDURE DIVISION.']
    for value in VALUES:
        lines.append(f'           MOVE {value} TO V')
        for i in range(len(PICS)):
            lines.append(f'           MOVE V TO E{i}')
            lines.append(f'           DISPLAY "E{i}[" E{i} "]"')
        lines += [
            '           COMPUTE R2 ROUNDED = V / 7',
            '           COMPUTE T2 = V / 7',
            '           MOVE V TO D2',
            '           MOVE V TO U2',
            '           DISPLAY "R2[" R2 "]"',
            '           DISPLAY "T2[" T2 "]"',
            '           DISPLAY "D2[" D2 "]"',
            '           DISPLAY "U2[" U2 "]"',
        ]
    lines.append('           STOP RUN.')
    return '\n'.join(lines) + '\n'


def python_lines() -> list[str]:
    out = []
    for value in VALUES:
        v = cd.move(Decimal(value), 9, 4)
        for i, pic in enumerate(PICS):
            out.append(f'E{i}[{cd.format_edited(v, pic)}]')
        r2 = cd.compute(v / 7, 2, rounded=True, int_digits=7)
        t2 = cd.compute(v / 7, 2, int_digits=7)
        out.append(f'R2[{cd.format_display(r2, 7, 2, signed=True)}]')
        out.append(f'T2[{cd.format_display(t2, 7, 2, signed=True)}]')
        out.append(f'D2[{cd.format_display(v, 5, 2, signed=True)}]')
        out.append(f'U2[{cd.format_display(v, 5, 2, signed=False)}]')
    return out


@needs_cobc
def test_matches_gnucobol(tmp_path):
    exe = compile_program(cobol_program(), settings)
    empty = tmp_path / 'in.txt'
    empty.write_text('', encoding='utf-8')
    cobol = run_program(exe, empty, settings)
    python = python_lines()
    assert len(cobol) == len(python)
    wrong = [
        f'value {VALUES[n // (len(PICS) + 4)]}: COBOL {c!r} Python {p!r}'
        for n, (c, p) in enumerate(zip(cobol, python, strict=True))
        if c != p
    ]
    assert not wrong, '\n'.join(wrong[:80])
