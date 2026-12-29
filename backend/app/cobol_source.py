"""Reads just enough of a COBOL source to run it and to explain what is not supported.

This is not a COBOL parser. It finds the input file (SELECT / ASSIGN / ORGANIZATION), the
layout of its record, and constructs ParityLoop cannot run. Anything it does not
understand is reported as unknown (None), never guessed.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .errors import ApiError

FREE_DIRECTIVE = '>>SOURCE FORMAT IS FREE'
_FREE = re.compile(r'>>\s*(?:SOURCE\s+)?(?:FORMAT\s+)?(?:IS\s+)?FREE', re.IGNORECASE)
_DIVISION_AT_LEFT = re.compile(r'^ {0,6}(?:IDENTIFICATION|ID|ENVIRONMENT|DATA|PROCEDURE)\s+DIVISION', re.IGNORECASE)


def is_free_format(source: str) -> bool:
    return bool(_FREE.search(source))


def normalize_format(source: str) -> str:
    """Marks free-format source as free, so the compiler, Gemini and we all read it the same way."""
    if is_free_format(source):
        return source
    if any(_DIVISION_AT_LEFT.match(line) for line in source.split('\n')):
        return f'       {FREE_DIRECTIVE}\n{source}'
    return source


def code_lines(source: str) -> list[tuple[int, str]]:
    """(1-based line number, code) without comments, sequence numbers or text past column 72."""
    free = is_free_format(source)
    found = []
    for number, raw in enumerate(source.split('\n'), start=1):
        line = raw.expandtabs(8)
        if '>>' in line:
            continue
        if not free:
            if line[6:7] in ('*', '/', 'D', 'd'):
                continue
            line = line[7:72]
        line = re.sub(r'\*>.*$', '', line)
        if line.strip():
            found.append((number, line))
    return found


def _mask_literals(text: str) -> str:
    """Blanks quoted text (keeping its length), so words inside strings are not read as code."""
    return re.sub(r'"[^"]*"|\'[^\']*\'', lambda m: m.group(0)[0] + '~' * (len(m.group(0)) - 2) + m.group(0)[0], text)


def _sentences(text: str) -> list[str]:
    masked = _mask_literals(text)
    parts, start = [], 0
    for m in re.finditer(r'\.(?=\s|$)', masked):
        parts.append(text[start : m.start()].strip())
        start = m.end()
    return [p for p in parts if p]


@dataclass
class DataItem:
    name: str
    level: int
    start: int
    length: int
    pic: str
    signed: bool = False
    separate: bool = False
    leading: bool = False
    overlaid: bool = False  # part of a REDEFINES, so its bytes have more than one meaning

    @property
    def numeric(self) -> bool:
        return bool(self.pic) and re.fullmatch(r'[S9VP()\d]+', self.pic) is not None


@dataclass
class InputFile:
    assign: str  # the external name the program opens
    line_sequential: bool
    width: int | None = None  # record width in characters, None when it could not be worked out
    items: list[DataItem] = field(default_factory=list)


def _pic_length(pic: str) -> int:
    expanded = re.sub(r'(.)\((\d+)\)', lambda m: m.group(1) * int(m.group(2)), pic)
    return len(re.sub(r'[SVP]', '', expanded))


_ENTRY = re.compile(r'^(\d{1,2})\s+(.*)$', re.DOTALL)
_BINARY = re.compile(r'\b(COMP(?:UTATIONAL)?(?:-\w+)?|PACKED-DECIMAL|BINARY[\w-]*|INDEX|POINTER)\b')


class _Unsupported(Exception):
    pass


def _layout(entries: list[str]) -> tuple[int, list[DataItem]]:
    """Width and elementary items of one 01 record."""
    parsed = []
    for entry in entries:
        match = _ENTRY.match(' '.join(entry.split()))
        if not match:
            raise _Unsupported
        level, rest = int(match.group(1)), match.group(2).upper()
        if level == 88:
            continue
        if level in (66, 78):
            raise _Unsupported
        words = rest.split()
        name = words[0] if words and words[0] not in ('PIC', 'PICTURE', 'REDEFINES', 'OCCURS') else 'FILLER'
        clean = _mask_literals(rest)
        pic = re.search(r'\bPIC(?:TURE)?\s+(?:IS\s+)?(\S+)', clean)
        occurs = re.search(r'\bOCCURS\s+(\d+)(?:\s+TO\s+(\d+))?', clean)
        if occurs and occurs.group(2):
            raise _Unsupported
        if _BINARY.search(clean):
            raise ApiError(
                'INVALID_INPUT',
                f'The input record has a binary or packed field ({name}). ParityLoop reads text records, '
                'so every input field must be PIC X or PIC 9 with DISPLAY usage.',
            )
        redefined = re.search(r'\bREDEFINES\s+(\S+)', clean)
        parsed.append(
            {
                'level': level,
                'name': name,
                'pic': pic.group(1) if pic else '',
                'times': int(occurs.group(1)) if occurs else 1,
                'redefines': redefined.group(1) if redefined else None,
                'separate': 'SEPARATE' in clean,
                'leading': 'LEADING' in clean,
            }
        )

    items: list[DataItem] = []

    def walk(index: int, start: int, overlaid: bool, keep: bool) -> tuple[int, int]:
        """Lays out entry `index` at `start`; returns (length, next index)."""
        entry = parsed[index]
        overlaid = overlaid or entry['redefines'] is not None
        nxt = index + 1
        if entry['pic']:
            length = _pic_length(entry['pic']) + (1 if entry['separate'] else 0)
        else:
            length, starts = 0, {}
            while nxt < len(parsed) and parsed[nxt]['level'] > entry['level']:
                child = parsed[nxt]
                once = keep and entry['times'] == 1
                if child['redefines'] is not None:
                    at = starts.get(child['redefines'])
                    if at is None:
                        raise _Unsupported
                    for item in items:
                        if at <= item.start < start + length:
                            item.overlaid = True
                    size, nxt = walk(nxt, at, True, once)
                    length = max(length, at + size - start)
                else:
                    starts[child['name']] = start + length
                    size, nxt = walk(nxt, start + length, overlaid, once)
                    length += size
        if entry['pic'] and keep:
            size = length
            for copy in range(entry['times']):
                items.append(
                    DataItem(
                        entry['name'],
                        entry['level'],
                        start + copy * size,
                        size,
                        entry['pic'],
                        'S' in entry['pic'],
                        entry['separate'],
                        entry['leading'],
                        overlaid,
                    )
                )
        return length * entry['times'], nxt

    total, end = walk(0, 0, False, True)
    if end != len(parsed) or total == 0:
        raise _Unsupported
    return total, items


def read_input_file(source: str) -> InputFile:
    """Finds the one input file. Raises INVALID_INPUT, with the reason, when the program cannot be run here."""
    text = '\n'.join(line for _, line in code_lines(source))
    masked = _mask_literals(text).upper()

    def refuse(message: str) -> ApiError:
        return ApiError('INVALID_INPUT', message)

    found = re.search(r'\bEXEC\s+(SQL|CICS|DLI)\b', masked)
    if found:
        raise refuse(
            f'This program uses EXEC {found.group(1)}. ParityLoop supports batch programs that read one text file '
            'and DISPLAY one result line per record.'
        )
    found = re.search(r'\bCOPY\s+([\w~"\'-]+)', masked)
    if found:
        name = text[found.start(1) : found.end(1)].strip('"\'')
        raise refuse(
            f'This program needs the copybook {name}. Paste its contents into the COBOL file and upload again.'
        )
    found = re.search(r'\bOPEN\s+(OUTPUT|EXTEND|I-O)\b', masked)
    if found:
        raise refuse(
            'This program writes to a file. ParityLoop compares what a program DISPLAYs, so change it to DISPLAY '
            'one FIELD=VALUE line per record.'
        )
    selects = [s for s in _sentences(text) if re.match(r'(?:.*\s)?SELECT\s', _mask_literals(s), re.I | re.S)]
    if not selects:
        raise refuse(
            'This program reads no input file (there is no SELECT). ParityLoop needs one input file, with one '
            'result line displayed per record.'
        )
    if len(selects) > 1:
        raise refuse(f'This program uses {len(selects)} files. ParityLoop supports exactly one input file.')
    if not re.search(r'\bDISPLAY\b', masked.split('PROCEDURE DIVISION', 1)[-1]):
        raise refuse('This program never uses DISPLAY, so there is no output to compare.')

    select = ' '.join(selects[0].split())
    upper = select.upper()
    organization = re.search(r'\bORGANIZATION\s+(?:IS\s+)?(LINE\s+SEQUENTIAL|SEQUENTIAL|INDEXED|RELATIVE)', upper)
    kind = (
        organization.group(1) if organization else ('LINE SEQUENTIAL' if 'LINE SEQUENTIAL' in upper else 'SEQUENTIAL')
    )
    if kind in ('INDEXED', 'RELATIVE'):
        raise refuse(f'The input file is {kind}. ParityLoop supports sequential text files only.')
    match = re.search(
        r'\bASSIGN\s+(?:TO\s+)?(?:(?:DYNAMIC|EXTERNAL|DISK|LINE\s+ADVANCING|FILE)\s+)*("[^"]*"|\'[^\']*\'|[\w-]+)',
        select,
        re.IGNORECASE,
    )
    if not match:
        raise refuse('The SELECT statement has no ASSIGN name, so the input file cannot be connected.')
    assign = match.group(1)
    if assign[0] in '"\'':
        assign = assign[1:-1]
    else:  # ASSIGN TO a data item: the program opens the name that item holds
        value = re.search(rf'\b{re.escape(assign)}\s+PIC\S*\s[^.]*?VALUE\s+(?:IS\s+)?["\']([^"\']+)["\']', text, re.I)
        assign = value.group(1).strip() if value else assign
    if re.search(r'[\\/:]', assign):
        raise refuse(f'The program opens the fixed path {assign}. Change it to ASSIGN TO "INFILE" and upload again.')

    result = InputFile(assign=assign, line_sequential='LINE' in kind)
    records = _fd_records(text)
    try:
        layouts = [_layout(r) for r in records]
    except _Unsupported:
        return result
    if layouts:
        result.width = max(width for width, _ in layouts)
        if len(layouts) == 1:
            result.items = layouts[0][1]
    return result


def _fd_records(text: str) -> list[list[str]]:
    section = re.search(
        r'\bFILE\s+SECTION\s*\.(.*?)(?:\b[\w-]+\s+SECTION\b|\bPROCEDURE\s+DIVISION\b)', text, re.I | re.S
    )
    if not section:
        return []
    records: list[list[str]] = []
    for sentence in _sentences(section.group(1)):
        if re.match(r'(FD|SD)\s', sentence, re.IGNORECASE):
            continue
        if re.match(r'0?1\s', sentence):
            records.append([])
        if records:
            records[-1].append(sentence)
    return records


_OVERPUNCH = 'pqrstuvwxy{}ABCDEFGHIJKLMNOPQR'


def _numeric_ok(value: str, item: DataItem) -> bool:
    if value.strip() == '':
        return True  # COBOL reads a blank numeric field as zero
    if item.separate:
        return bool(re.fullmatch(r'[+-] *\d+| *\d+[+-]', value))
    if item.signed:
        return bool(re.fullmatch(rf' *\d*[\d{_OVERPUNCH}]|[{_OVERPUNCH}]\d*', value))
    return bool(re.fullmatch(r' *\d+', value))


def check_records_fit(records: list[str], source: str, info: InputFile) -> None:
    """Refuses input that does not fit the program's record, naming the line and the field."""
    if info.width is not None and records and len(records[0]) != info.width:
        raise ApiError(
            'INVALID_INPUT',
            f'The input records are {len(records[0])} characters wide, but this program reads '
            f'{info.width}-character records. Check that the input file belongs to this program.',
        )
    if re.search(r'\bNUMERIC\b', '\n'.join(line for _, line in code_lines(source)), re.IGNORECASE):
        return  # the program checks its own data, so bad digits are a case worth testing
    checked = [i for i in info.items if i.numeric and not i.overlaid]
    for number, record in enumerate(records, start=1):
        for item in checked:
            value = record[item.start : item.start + item.length]
            if not _numeric_ok(value, item):
                raise ApiError(
                    'INVALID_INPUT',
                    f'Line {number} of the input file has "{value}" in {item.name} (columns {item.start + 1}-'
                    f'{item.start + item.length}), which must be a number (PIC {item.pic}).',
                )


def program_code(source: str) -> str:
    """The program without comments and spacing, so an edited sample is not mistaken for the original."""
    return '\n'.join(' '.join(line.split()) for _, line in code_lines(source))
