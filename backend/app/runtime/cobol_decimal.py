"""COBOL number semantics for ported Python. Standard library only; never uses float.

Generated code imports this module as `cobol_decimal`. Everything takes and returns
`decimal.Decimal` (or str for display), so money never passes through binary floats.

API
---
D(x) -> Decimal
    Decimal from int, str or Decimal. Floats are refused.

parse_display(text, digits, scale, signed=False) -> Decimal
    Read a zoned DISPLAY field from an input record. `digits` is the total digit count,
    `scale` the digits after the implied decimal point (V). PIC 9(7)V99 is digits=9,
    scale=2: '000100000' -> Decimal('1000.00'). Signed fields accept a leading or
    trailing '+'/'-', or a trailing overpunch (GnuCOBOL 'p'-'y', or IBM '{', 'A'-'I',
    '}', 'J'-'R'). Spaces read as zeros.

compute(value, places, rounded=False, int_digits=None, on_size_error=False) -> Decimal
    Store a result the way COMPUTE / ADD / MULTIPLY ... GIVING does:
    ROUNDED rounds half away from zero, otherwise truncates toward zero, to `places`
    decimals. With `int_digits` (digits before the point in the target PIC), a result
    that does not fit raises SizeError when on_size_error=True (the statement had
    ON SIZE ERROR), otherwise the high-order digits are dropped like COBOL does.

move(value, int_digits, places, signed=True) -> Decimal
    MOVE to a numeric field: truncate decimals beyond `places`, drop high-order digits
    beyond `int_digits`, and drop the sign when the target is unsigned.

format_edited(value, pic) -> str
    The text GnuCOBOL DISPLAYs for a numeric-edited field, e.g. '-9(7).99', 'Z(6)9.99',
    '--,---,--9.99', '9(5).99-', '+9(5).99', '$$$,$$9.99', 'ZZZ9.99CR'. The value is
    first moved to the picture (truncating both ends).

format_display(value, int_digits, places, signed=False) -> str
    The text GnuCOBOL DISPLAYs for an unedited DISPLAY numeric field such as
    PIC S9(5)V99: '-00123.45' (sign in front when signed, point shown when V is used).

class SizeError(ArithmeticError)
    Raised by compute(..., on_size_error=True) when the result does not fit.

Importing this module sets the decimal context to 60 significant digits (COBOL allows 38),
so intermediate results in expressions are exact enough and only the final store
(compute / move) rounds or truncates.
"""

from __future__ import annotations

import re
from decimal import ROUND_DOWN, ROUND_HALF_UP, Decimal, getcontext, localcontext

__all__ = ['D', 'SizeError', 'compute', 'format_display', 'format_edited', 'move', 'parse_display']

PRECISION = 60
_NEG_OVERPUNCH = {
    **{c: str(i) for i, c in enumerate('pqrstuvwxy')},
    '}': '0',
    **{c: str(i + 1) for i, c in enumerate('JKLMNOPQR')},
}
_POS_OVERPUNCH = {'{': '0', **{c: str(i + 1) for i, c in enumerate('ABCDEFGHI')}}


# Expressions in generated code (a * b / 12) are evaluated before compute() sees them, so
# the thread's context must already carry enough digits. COBOL itself allows 38.
getcontext().prec = PRECISION


class SizeError(ArithmeticError):
    """A COBOL ON SIZE ERROR condition: the result has too many integer digits."""


def D(value: int | str | Decimal) -> Decimal:  # noqa: N802 - short name used in generated code
    if isinstance(value, float):
        raise TypeError('cobol_decimal refuses floats; pass a str or int')
    return value if isinstance(value, Decimal) else Decimal(value)


def _quantum(places: int) -> Decimal:
    return Decimal(1).scaleb(-places)


def parse_display(text: str, digits: int, scale: int, signed: bool = False) -> Decimal:
    raw = text.replace(' ', '0')
    negative = False
    if signed and raw:
        if raw[0] in '+-':
            negative, raw = raw[0] == '-', raw[1:]
        elif raw[-1] in '+-':
            negative, raw = raw[-1] == '-', raw[:-1]
        elif raw[-1] in _NEG_OVERPUNCH:
            negative, raw = True, raw[:-1] + _NEG_OVERPUNCH[raw[-1]]
        elif raw[-1] in _POS_OVERPUNCH:
            raw = raw[:-1] + _POS_OVERPUNCH[raw[-1]]
    if not raw.isdigit() or len(raw) != digits:
        raise ValueError(f'not a {digits}-digit DISPLAY number: {text!r}')
    value = Decimal(int(raw)).scaleb(-scale)
    return -value if negative else value


def _drop_high_digits(value: Decimal, int_digits: int) -> Decimal:
    limit = Decimal(10) ** int_digits
    magnitude = abs(value) % limit
    return -magnitude if value < 0 else magnitude


def compute(
    value: Decimal | int | str,
    places: int,
    rounded: bool = False,
    int_digits: int | None = None,
    on_size_error: bool = False,
) -> Decimal:
    with localcontext() as ctx:
        ctx.prec = PRECISION
        result = D(value).quantize(_quantum(places), rounding=ROUND_HALF_UP if rounded else ROUND_DOWN)
        if int_digits is not None and abs(result) >= Decimal(10) ** int_digits:
            if on_size_error:
                raise SizeError(f'{result} does not fit in {int_digits} integer digits')
            result = _drop_high_digits(result, int_digits)
        return result


def move(value: Decimal | int | str, int_digits: int, places: int, signed: bool = True) -> Decimal:
    with localcontext() as ctx:
        ctx.prec = PRECISION
        result = _drop_high_digits(D(value).quantize(_quantum(places), rounding=ROUND_DOWN), int_digits)
        if not signed:
            result = abs(result)
        return result + 0 if result != 0 else Decimal(0).quantize(_quantum(places))


def format_display(value: Decimal | int | str, int_digits: int, places: int, signed: bool = False) -> str:
    stored = move(value, int_digits, places, signed)
    digits = str(int(abs(stored).scaleb(places))).zfill(int_digits + places)
    if places:
        digits = digits[:int_digits] + '.' + digits[int_digits:]
    if not signed:
        return digits
    return ('-' if stored < 0 else '+') + digits


def expand_pic(pic: str) -> str:
    return re.sub(r'(.)\((\d+)\)', lambda m: m.group(1) * int(m.group(2)), pic.upper().replace(' ', ''))


def format_edited(value: Decimal | int | str, pic: str) -> str:
    p = expand_pic(pic)
    trailing = ''
    for tail in ('CR', 'DB', '-', '+'):
        if p.endswith(tail) and len(p) > len(tail):
            trailing, p = tail, p[: -len(tail)]
            break
    leading_sign = ''
    float_char = ''
    if p[:1] in '+-$' and p[:2] != p[:1] * 2:
        leading_sign, p = p[0], p[1:]
    elif p[:1] in '+-$' and p[:2] == p[:1] * 2:
        float_char = p[0]

    # Digit positions: 9, Z, *, and every floating symbol except the first one.
    slots: list[tuple[int, str]] = []  # (index in p, kind)
    seen_float = False
    for i, ch in enumerate(p):
        if ch in '9Z*':
            slots.append((i, ch))
        elif float_char and ch == float_char:
            if seen_float:
                slots.append((i, 'F'))
            seen_float = True
    point = p.find('.')
    places = sum(1 for i, _ in slots if point != -1 and i > point)
    int_digits = len(slots) - places

    number = move(value, int_digits, places, signed=True)
    negative = number < 0
    # GnuCOBOL quirk: a trailing sign keeps the source's sign even when the value truncates to zero.
    source_negative = D(value) < 0
    digits = str(int(abs(number).scaleb(places))).zfill(len(slots))
    digit_at = {index: digits[n] for n, (index, _) in enumerate(slots)}
    kind_at = dict(slots)

    all_zero = int(digits) == 0
    suppress_kinds = {'Z', '*', 'F'}
    every_slot_suppressible = all(kind in suppress_kinds for _, kind in slots)
    blank_all = all_zero and every_slot_suppressible and '*' not in p

    out: list[str] = []
    suppressing = True
    float_sign_index = None
    fill_for = '*' if '*' in p else ' '
    for i, ch in enumerate(p):
        if i in kind_at:
            d = digit_at[i]
            kind = kind_at[i]
            if suppressing and kind in suppress_kinds and d == '0' and not (point != -1 and i > point and not all_zero):
                out.append('*' if kind == '*' else ' ')
                if kind == 'F':
                    float_sign_index = len(out) - 1
                continue
            suppressing = False
            out.append(d)
        elif float_char and ch == float_char:  # the first floating symbol
            out.append(' ')
            float_sign_index = len(out) - 1
        elif ch in ',B0/':
            if suppressing:
                out.append(fill_for)
                if float_char and float_sign_index is not None and fill_for == ' ':
                    float_sign_index = len(out) - 1
            else:
                out.append({'B': ' '}.get(ch, ch))
        elif ch == '.':
            suppressing = False
            out.append('.')
        elif ch == 'V':
            continue
        else:
            out.append(ch)

    if float_char:
        if float_char == '$':
            symbol = '$'
        elif float_char == '-':
            symbol = '-' if negative else ' '
        else:
            symbol = '-' if negative else '+'
        target = float_sign_index if float_sign_index is not None else 0
        out[target] = symbol

    text = ''.join(out)
    if blank_all:
        text = ' ' * len(text)
    if leading_sign == '-':
        text = ('-' if negative else ' ') + text
    elif leading_sign == '+':
        text = ('-' if negative else '+') + text
    elif leading_sign == '$':
        text = '$' + text
    if trailing == '-':
        text += '-' if source_negative else ' '
    elif trailing == '+':
        text += '-' if source_negative else '+'
    elif trailing in ('CR', 'DB'):
        text += trailing if negative else '  '
    return text
