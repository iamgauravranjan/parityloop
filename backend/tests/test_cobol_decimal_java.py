"""CobolDecimal.java semantics and GnuCOBOL comparison tests."""

import shutil
import subprocess
import sys
from decimal import Decimal
from pathlib import Path

import pytest

from app.config import settings
from app.runners.cobol import compile_program, run_program

sys.path.insert(0, str(settings.runtime_dir))
import cobol_decimal as cd  # noqa: E402


HELPER = settings.runtime_dir / 'CobolDecimal.java'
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
VALUES = ['0', '1', '-1', '0.005', '-0.005', '12.345', '-12.345', '1234.5', '-1234.5',
          '1234567.891', '-98765.4321']

needs_java = pytest.mark.skipif(
    not shutil.which('javac') or not shutil.which('java'),
    reason='javac and java are required',
)


HARNESS = r"""
import java.math.BigDecimal;

public class CobolDecimalCheck {
    public static void main(String[] args) {
        System.out.println("D_LONG=" + CobolDecimal.D(123L).toPlainString());
        System.out.println("D_STRING=" + CobolDecimal.D("123.45").toPlainString());
        System.out.println("PARSE=" + CobolDecimal.parseDisplay("000100000", 9, 2).toPlainString());
        System.out.println("NEG=" + CobolDecimal.parseDisplay("001234u", 7, 2, true).toPlainString());
        System.out.println("PARSE_MINUS_TRAIL=" + CobolDecimal.parseDisplay("0012345-", 7, 2, true).toPlainString());
        System.out.println("PARSE_POS_OVERPUNCH=" + CobolDecimal.parseDisplay("001234E", 7, 2, true).toPlainString());
        System.out.println("PARSE_NEG_OVERPUNCH=" + CobolDecimal.parseDisplay("001234N", 7, 2, true).toPlainString());
        System.out.println("ROUND=" + CobolDecimal.compute(new BigDecimal("2.345"), 2, true, null, false));
        System.out.println("TRUNC=" + CobolDecimal.compute(new BigDecimal("-2.349"), 2, false, null, false));
        System.out.println("ROUND_NEG=" + CobolDecimal.compute(new BigDecimal("-2.345"), 2, true, null, false));
        System.out.println("TRUNC_POS=" + CobolDecimal.compute(new BigDecimal("2.349"), 2, false, null, false));
        System.out.println("OVERFLOW_DROP=" + CobolDecimal.compute(new BigDecimal("12345.6"), 1, false, 3, false));
        try {
            CobolDecimal.compute(new BigDecimal("12345.6"), 1, false, 3, true);
        } catch (CobolDecimal.SizeError e) {
            System.out.println("SIZE=ERROR");
        }
        System.out.println("MOVE_UNSIGNED=" + CobolDecimal.move(new BigDecimal("-12.345"), 5, 2, false).toPlainString());
        System.out.println("MOVE_OVERFLOW=" + CobolDecimal.move(new BigDecimal("123456.7"), 3, 1, true).toPlainString());
        System.out.println("DISPLAY_SIGNED=" + CobolDecimal.formatDisplay(new BigDecimal("-123.45"), 5, 2, true));
        System.out.println("DISPLAY_UNSIGNED=" + CobolDecimal.formatDisplay(new BigDecimal("-123.45"), 5, 2, false));
        System.out.println("NEG_ZERO_TRAIL=" + CobolDecimal.formatEdited(new BigDecimal("-0.004"), "9(7).99-"));
        System.out.println("DIV_ROUND=" + CobolDecimal.compute(new BigDecimal("10").divide(new BigDecimal("3"), CobolDecimal.INTERMEDIATE_CONTEXT), 2, true, null, false));
        System.out.println("DIV_TRUNC=" + CobolDecimal.compute(new BigDecimal("-10").divide(new BigDecimal("3"), CobolDecimal.INTERMEDIATE_CONTEXT), 2, false, null, false));
        String[] pics = args;
        String[] values = {"0", "1", "-1", "0.005", "-0.005", "12.345", "-12.345",
            "1234.5", "-1234.5", "1234567.891", "-98765.4321"};
        for (String value : values) {
            BigDecimal v = CobolDecimal.move(new BigDecimal(value), 9, 4, true);
            for (int i = 0; i < pics.length; i++) {
                System.out.println("E" + i + "[" + CobolDecimal.formatEdited(v, pics[i]) + "]");
            }
            BigDecimal r2 = CobolDecimal.compute(v.divide(new BigDecimal("7"), CobolDecimal.INTERMEDIATE_CONTEXT),
                2, true, 7, false);
            BigDecimal t2 = CobolDecimal.compute(v.divide(new BigDecimal("7"), CobolDecimal.INTERMEDIATE_CONTEXT),
                2, false, 7, false);
            System.out.println("R2[" + CobolDecimal.formatDisplay(r2, 7, 2, true) + "]");
            System.out.println("T2[" + CobolDecimal.formatDisplay(t2, 7, 2, true) + "]");
            System.out.println("D2[" + CobolDecimal.formatDisplay(v, 5, 2, true) + "]");
            System.out.println("U2[" + CobolDecimal.formatDisplay(v, 5, 2, false) + "]");
        }
    }
}
""".strip()


@needs_java
def run_java_helper(tmp_path):
    classes = tmp_path / 'classes'
    classes.mkdir()
    harness = tmp_path / 'CobolDecimalCheck.java'
    harness.write_text(HARNESS, encoding='utf-8')
    subprocess.run(
        ['javac', '--release', '21', '-d', str(classes), str(HELPER), str(harness)],
        check=True,
        capture_output=True,
        text=True,
    )
    return subprocess.run(
        ['java', '-cp', str(classes), 'CobolDecimalCheck', *PICS],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.splitlines()


@needs_java
def test_helper_semantics(tmp_path):
    lines = run_java_helper(tmp_path)
    assert 'D_LONG=123' in lines
    assert 'D_STRING=123.45' in lines
    assert 'PARSE=1000.00' in lines
    assert 'NEG=-123.45' in lines
    assert 'PARSE_MINUS_TRAIL=-123.45' in lines
    assert 'PARSE_POS_OVERPUNCH=123.45' in lines
    assert 'PARSE_NEG_OVERPUNCH=-123.45' in lines
    assert 'ROUND=2.35' in lines
    assert 'TRUNC=-2.34' in lines
    assert 'ROUND_NEG=-2.35' in lines
    assert 'TRUNC_POS=2.34' in lines
    assert 'OVERFLOW_DROP=345.6' in lines
    assert 'SIZE=ERROR' in lines
    assert 'MOVE_UNSIGNED=12.34' in lines
    assert 'MOVE_OVERFLOW=456.7' in lines
    assert 'DISPLAY_SIGNED=-00123.45' in lines
    assert 'DISPLAY_UNSIGNED=00123.45' in lines
    assert 'NEG_ZERO_TRAIL=0000000.00-' in lines
    assert 'DIV_ROUND=3.33' in lines
    assert 'DIV_TRUNC=-3.33' in lines
    assert 'PARSE_MINUS_TRAIL=-123.45' in lines
    assert lines.count('PARSE_POS_OVERPUNCH=123.45') == 1
    assert 'PARSE_POS_OVERPUNCH=' + str(cd.parse_display('001234E', 7, 2, signed=True)) in lines
    assert 'PARSE_NEG_OVERPUNCH=' + str(cd.parse_display('001234N', 7, 2, signed=True)) in lines
    assert 'NEG=' + str(cd.parse_display('001234u', 7, 2, signed=True)) in lines
    assert 'NEG_ZERO_TRAIL=' + cd.format_edited(Decimal('-0.004'), '9(7).99-') in lines
    assert 'MOVE_UNSIGNED=' + str(cd.move(Decimal('-12.345'), 5, 2, signed=False)) in lines
    assert 'MOVE_OVERFLOW=' + str(cd.move(Decimal('123456.7'), 3, 1)) in lines
    assert 'DISPLAY_SIGNED=' + cd.format_display(Decimal('-123.45'), 5, 2, signed=True) in lines
    assert 'DISPLAY_UNSIGNED=' + cd.format_display(Decimal('-123.45'), 5, 2, signed=False) in lines
    assert 'DIV_ROUND=' + str(cd.compute(Decimal('10') / Decimal('3'), 2, rounded=True)) in lines
    assert 'DIV_TRUNC=' + str(cd.compute(Decimal('-10') / Decimal('3'), 2)) in lines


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


@needs_java
@pytest.mark.skipif(not settings.cobc, reason='GnuCOBOL (cobc) is not installed')
def test_java_matches_gnucobol_and_python(tmp_path):
    exe = compile_program(cobol_program(), settings)
    empty = tmp_path / 'in.txt'
    empty.write_text('', encoding='utf-8')
    cobol = run_program(exe, empty, settings)
    java = run_java_helper(tmp_path)[20:]
    python = python_lines()
    assert len(cobol) == len(python) == len(java)
    mismatches = [
        f'COBOL {c!r} Java {j!r} Python {p!r}'
        for c, j, p in zip(cobol, java, python, strict=True)
        if c != j or c != p
    ]
    assert not mismatches, '\n'.join(mismatches[:80])
