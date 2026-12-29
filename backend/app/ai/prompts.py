"""Prompts and JSON response schemas for the Gemini modernizer."""

from __future__ import annotations

import ast
from functools import cache

from ..config import settings
from .interface import Analysis, Mismatch

IO_CONVENTION = """\
Program I/O convention (the COBOL program and your Python follow the same one):
- Input: a text file with one fixed-width record per line. Python receives the lines as
  `records: list[str]` (no newline characters). A line may be shorter than the record
  layout when it ends in spaces (line sequential files drop trailing spaces), so pad with
  `record.ljust(width)` before slicing.
- Output: exactly one line per input record, in input order, `FIELD=VALUE;FIELD=VALUE`,
  the same field names, order and text the COBOL DISPLAY statement produces.
  Leading and trailing spaces in a value do not matter; everything else must be identical.
- Values kept in WORKING-STORAGE carry over from one record to the next unless the program
  resets them. Keep that state across `records` inside `run` (never in module globals).
- The input file name and organization do not matter to the port; `records` always has one
  string per record.
- Python: one module that defines `def run(records: list[str]) -> list[str]`. It may import
  only the standard library and `cobol_decimal`. Never use float for any number.
"""

COBOL_RULES = """\
COBOL rules that ports usually get wrong:
- Fixed format (unless the source starts with >>SOURCE FORMAT IS FREE): only columns 8-72
  are code. Text from column 73 on is ignored by the compiler, even in the middle of a
  statement. Column 7 '*' marks a comment line.
- ROUNDED rounds half away from zero. Without ROUNDED, results are truncated toward zero.
- Storing a result into a field that is too small silently drops the high-order digits,
  unless the statement has ON SIZE ERROR (then the target keeps its old value and the
  SIZE ERROR branch runs). So every COMPUTE, ADD, SUBTRACT, MULTIPLY and DIVIDE must also be
  given the integer digits of its target field, even when an overflow looks impossible: for a
  target PIC 9(4)V99 write cobol_decimal.compute(value, 2, rounded=True, int_digits=4), with
  rounded=False when the statement has no ROUNDED. IF statements after it see the stored value.
- MOVE to a numeric field truncates extra decimals and drops high-order digits; MOVE to an
  unsigned field drops the sign.
- Implied decimal point: PIC 9(7)V99 is 9 digits in the record, the last 2 are decimals.
  S and V take no character in the record, so PIC S9(7)V99 is also 9 characters. The digits
  argument of cobol_decimal.parse_display is the total, decimals included: PIC S9(7)V99 is
  cobol_decimal.parse_display(text, 9, 2, signed=True). In compute, move and format_display,
  int_digits counts only the digits before the V (7 here).
- DIVIDE ... REMAINDER, PERFORM VARYING, EVALUATE and nested IF follow COBOL semantics;
  intermediate fields keep only the digits their PIC allows.
- Numeric-edited output (Z, -, +, $, comma, CR, DB, *) must be produced with
  cobol_decimal.format_edited(value, pic) using the exact PIC of the displayed field.
  An unedited numeric field (PIC S9(5)V99) is displayed with cobol_decimal.format_display.
"""


@cache
def runtime_api() -> str:
    path = settings.runtime_dir / 'cobol_decimal.py'
    doc = ast.get_docstring(ast.parse(path.read_text(encoding='utf-8'))) or ''
    return f'The `cobol_decimal` module (import cobol_decimal as cd):\n{doc}\n'


def numbered(cobol_source: str) -> str:
    return '\n'.join(f'{n:4d}|{line}' for n, line in enumerate(cobol_source.split('\n'), start=1))


SYSTEM_PORTER = (
    'You port legacy COBOL (banking interest and fee logic) to Python that gives exactly the '
    'same output, digit for digit and character for character, on every input. You follow '
    'COBOL semantics, not what the code seems to intend: if COBOL truncates, you truncate.\n\n'
    + IO_CONVENTION
    + '\n'
    + COBOL_RULES
)


def system_porter() -> str:
    return SYSTEM_PORTER + '\n' + runtime_api()


SYSTEM_ANALYST = (
    'You analyse legacy COBOL programs before they are ported to Python. You list the business '
    'rules in plain language, point at the lines that are easy to port wrongly, and describe the '
    'input record layout.\n\n' + COBOL_RULES
)

SYSTEM_BASELINE = 'You convert COBOL programs to Python.\n\n' + IO_CONVENTION


def analyze_prompt(cobol_source: str) -> str:
    return f"""Analyse this COBOL program. Lines are numbered as `NNNN|` followed by the line as written.

Return JSON with:
- rules: each business rule in one plain sentence a bank analyst understands, with the
  COBOL line numbers it comes from. Set needs_review true when a human should confirm the
  rule (rounding, truncation, caps, overflow, special cases such as a 0 term), and give the
  reason; otherwise reason is an empty string. Ids are r1, r2, ...
- traps: lines where a straightforward Python port would differ from COBOL. type is a short
  tag such as ROUNDED, TRUNCATION, SIZE ERROR, SIGN, REDEFINES, COMP-3, COLUMN 73,
  EDITED PIC, DIVIDE REMAINDER. severity is low, medium or high.
- input_layout: the fields of the input record in order, with 0-based start, length in
  characters (a SIGN ... SEPARATE field has one extra character) and the PIC as written.

COBOL:
{numbered(cobol_source)}
"""


def _analysis_summary(analysis: Analysis) -> str:
    lines = ['Analysis of the program:']
    lines += [f'- rule {r.id} (lines {r.cobol_lines}): {r.text}' for r in analysis.rules]
    lines += [f'- trap at line {t.line}: {t.type} ({t.severity})' for t in analysis.traps]
    if analysis.input_layout:
        layout = ', '.join(f'{f.name} [{f.start}:{f.start + f.length}] PIC {f.pic}' for f in analysis.input_layout)
        lines.append(f'- input record layout: {layout}')
    return '\n'.join(lines)


def translate_prompt(cobol_source: str, analysis: Analysis) -> str:
    return f"""Port this COBOL program to Python following the convention and rules above.

{_analysis_summary(analysis)}

COBOL (numbered `NNNN|line as written`):
{numbered(cobol_source)}

Return JSON with python_code: the complete module, no Markdown fences.
"""


def repair_prompt(cobol_source: str, analysis: Analysis, previous_code: str, mismatches: list[Mismatch]) -> str:
    cases = '\n'.join(
        f'- record {m.record}: input {m.input_record!r}, field {m.field}: COBOL printed {m.expected!r}, '
        f'Python printed {m.got!r}'
        for m in mismatches
    )
    return f"""Your Python port gives different output from the COBOL program.
The first cases below are the simplest inputs we found that still fail.

Mismatches:
{cases}

{_analysis_summary(analysis)}

COBOL (numbered `NNNN|line as written`):
{numbered(cobol_source)}

Previous Python:
{previous_code}

Find the COBOL behaviour behind every mismatch and fix the port. Keep everything that
already matches. Return JSON with python_code: the complete corrected module, no Markdown fences.
"""


JAVA_IO_CONVENTION = """\
Java port I/O convention:
- public final class Ported with public static void main(String[] args). args[0] is the input
  file path. Read fixed-width records from that file and print exactly one output line per
  record as FIELD=VALUE;FIELD=VALUE.
- A line may be shorter than the record layout when it ends in spaces, so pad it to the full
  width before calling substring.
- Values kept in WORKING-STORAGE carry over from one record to the next unless the program
  resets them.
- Leading and trailing spaces in a value do not matter; everything else must be identical.
- Allowed imports: java.* standard library and CobolDecimal. CobolDecimal is in the
  default package. No third-party libraries.
- Use java.math.BigDecimal only for decimal values; never double or float.
- Compiler: javac --release 21.
- A person reviews the code: one statement per line, indented by 4 spaces.

CobolDecimal signatures:
- D(BigDecimal), D(long), D(String) -> BigDecimal
- parseDisplay(String text, int digits, int scale) -> BigDecimal
- parseDisplay(String text, int digits, int scale, boolean signed) -> BigDecimal
- compute(BigDecimal value, int places) -> BigDecimal
- compute(BigDecimal value, int places, boolean rounded) -> BigDecimal
- compute(BigDecimal value, int places, boolean rounded, Integer intDigits, boolean onSizeError) -> BigDecimal
- move(BigDecimal value, int intDigits, int places, boolean signed) -> BigDecimal
- formatDisplay(BigDecimal value, int intDigits, int places, boolean signed) -> String
- formatEdited(BigDecimal value, String pic) -> String
- INTERMEDIATE_CONTEXT is a java.math.MathContext for 60-digit HALF_EVEN intermediate maths.
- SizeError is thrown by compute on ON SIZE ERROR.
"""

JAVA_SYSTEM_PORTER = (
    'You port legacy COBOL banking programs to Java that gives exactly the same output on every '
    'input. You follow COBOL semantics, not what the code seems to intend.\n\n'
    + JAVA_IO_CONVENTION
    + '\n'
    + COBOL_RULES.replace('cobol_decimal.format_edited', 'CobolDecimal.formatEdited')
    .replace('cobol_decimal.format_display', 'CobolDecimal.formatDisplay')
    .replace(
        'cobol_decimal.compute(value, 2, rounded=True, int_digits=4)', 'CobolDecimal.compute(value, 2, true, 4, false)'
    )
    .replace('rounded=False', 'false for the third argument')
    .replace('cobol_decimal.parse_display(text, 9, 2, signed=True)', 'CobolDecimal.parseDisplay(text, 9, 2, true)')
    .replace('cobol_decimal.parse_display', 'CobolDecimal.parseDisplay')
    .replace('format_display,', 'formatDisplay,')
    .replace('int_digits counts', 'intDigits counts')
)


def translate_java_prompt(cobol_source: str, analysis: Analysis) -> str:
    return f"""Port this COBOL program to Java following the convention and rules above.

{JAVA_IO_CONVENTION}

{_analysis_summary(analysis)}

COBOL (numbered `NNNN|line as written`):
{numbered(cobol_source)}

Return JSON with java_code: the complete source for public class Ported, no Markdown fences.
"""


def repair_java_prompt(
    cobol_source: str,
    analysis: Analysis,
    previous_code: str,
    mismatches: list[Mismatch],
    compile_error: str | None = None,
) -> str:
    cases = '\n'.join(
        f'- record {m.record}: input {m.input_record!r}, field {m.field}: COBOL printed {m.expected!r}, '
        f'Java printed {m.got!r}'
        for m in mismatches
    )
    compile_section = f'\nJava compile error:\n{compile_error}\n' if compile_error else ''
    mismatches_section = f'Mismatches:\n{cases}\n' if cases else ''
    return f"""Your Java port differs from COBOL or fails to compile.
{compile_section}
{mismatches_section}
{_analysis_summary(analysis)}

COBOL (numbered `NNNN|line as written`):
{numbered(cobol_source)}

Previous Java:
{previous_code}

Fix the Java port and keep behaviour that already matches. Return JSON with java_code:
the complete corrected source for public class Ported, no Markdown fences.
"""


def one_shot_prompt(cobol_source: str) -> str:
    return f"""Convert this COBOL program to Python.

COBOL:
{cobol_source}

Return JSON with python_code: the complete module, no Markdown fences.
"""


ANALYSIS_SCHEMA = {
    'type': 'object',
    'properties': {
        'rules': {
            'type': 'array',
            'items': {
                'type': 'object',
                'properties': {
                    'id': {'type': 'string'},
                    'text': {'type': 'string'},
                    'cobol_lines': {'type': 'array', 'items': {'type': 'integer'}},
                    'needs_review': {'type': 'boolean'},
                    'reason': {'type': 'string'},
                },
                'required': ['id', 'text', 'cobol_lines', 'needs_review', 'reason'],
            },
        },
        'traps': {
            'type': 'array',
            'items': {
                'type': 'object',
                'properties': {
                    'line': {'type': 'integer'},
                    'type': {'type': 'string'},
                    'severity': {'type': 'string', 'enum': ['low', 'medium', 'high']},
                },
                'required': ['line', 'type', 'severity'],
            },
        },
        'input_layout': {
            'type': 'array',
            'items': {
                'type': 'object',
                'properties': {
                    'name': {'type': 'string'},
                    'start': {'type': 'integer'},
                    'length': {'type': 'integer'},
                    'pic': {'type': 'string'},
                },
                'required': ['name', 'start', 'length', 'pic'],
            },
        },
    },
    'required': ['rules', 'traps', 'input_layout'],
}

CODE_SCHEMA = {
    'type': 'object',
    'properties': {'python_code': {'type': 'string'}},
    'required': ['python_code'],
}

JAVA_CODE_SCHEMA = {
    'type': 'object',
    'properties': {'java_code': {'type': 'string'}},
    'required': ['java_code'],
}
