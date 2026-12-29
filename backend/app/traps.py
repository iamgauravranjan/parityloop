"""Finds where a COBOL program hides money bugs, and which records actually trigger them.

A trap only matters when it changes an output. So for each suspicious statement the scanner makes a
copy of the COBOL with that one behaviour removed (ROUNDED taken out, a too-small field widened, ...),
which prints what a port that misses the trap would print. Both programs run on the same records:
every record where they differ triggers the trap. This is measured with GnuCOBOL, not guessed by the AI.
"""

from __future__ import annotations

import re
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from itertools import zip_longest
from pathlib import Path

from .ai.interface import Mismatch, Trap
from .cobol_flow import Flow, Statement
from .cobol_source import code_lines, is_free_format
from .config import Settings
from .errors import ApiError
from .parity import compare
from .runners.cobol import CobolProgram

MAX_PROBES = 24
MAX_TRIED = 600
RUN_TIMEOUT = 5.0
ARITHMETIC = ('COMPUTE', 'ADD', 'SUBTRACT', 'MULTIPLY', 'DIVIDE')
_PIC = re.compile(
    r'^(?P<head>\s*\d{1,2}\s+(?P<name>[\w-]+)\s+PIC(?:TURE)?\s+(?:IS\s+)?)(?P<sign>S?)(?P<int>9+(?:\((?P<n>\d+)\))?)(?P<rest>V[\d9()]+)?(?=[\s.]|$)',
    re.IGNORECASE,
)

# kind -> (what COBOL does there, what straightforward Python does instead)
EXPLAIN: dict[str, tuple[str, str]] = {
    'ROUNDED': (
        'Rounds half away from zero, on the exact decimal value.',
        'Truncates, or uses round(), which rounds half to even on a binary float. The last digit is off.',
    ),
    'TRUNCATION': (
        'Has no ROUNDED, so it cuts off the extra decimals when it stores the result.',
        'Rounds the result, or keeps every decimal and carries them into the next step.',
    ),
    'SIZE OVERFLOW': (
        'The field is too small for some results. COBOL silently drops the leading digits and carries on.',
        'Keeps the full number, because Python and Java numbers have no fixed size.',
    ),
    'SIZE ERROR': (
        'When the result does not fit, the field keeps its old value and the ON SIZE ERROR code runs.',
        'Stores the full number and never runs the error branch.',
    ),
    'SIGN': (
        'The field has no S in its PIC, so storing a negative result drops the minus sign.',
        'Keeps the negative number.',
    ),
    'SIGNED FIELD': (
        'The field carries a sign, inside its last digit or as a + or - character of its own.',
        'Reads the text as a plain number, and fails or loses the sign.',
    ),
    'COMP-3': (
        'Stores the number as packed decimal with exactly the digits its PIC allows.',
        'Uses a float or an unlimited number, which keeps digits COBOL would have cut.',
    ),
    'REDEFINES': (
        'Reads the same bytes in a second layout.',
        'Treats the two layouts as separate variables, so a change in one is missed in the other.',
    ),
    'EDITED PIC': (
        'Prints the number through an edit pattern: blanks for leading zeros, fixed decimals, sign or CR.',
        'Prints the bare number, so width, sign or decimals differ.',
    ),
    'COLUMN 73': (
        'Ignores everything after column 72, even in the middle of a number.',
        'Reads the whole line, including text COBOL never saw.',
    ),
    'DIVIDE REMAINDER': (
        'Computes the remainder from the truncated quotient.',
        'Uses %, which gives a different sign for negative numbers.',
    ),
}
UNKNOWN = (
    'The analysis flagged this line as easy to port wrongly.',
    'A direct translation may give a different value here.',
)


_DECLARED = re.compile(r'\bPIC(?:TURE)?\s+(?:IS\s+)?(S?)', re.IGNORECASE)


def explain(kind: str, code: str, measured: bool) -> tuple[str, str]:
    """What COBOL and a naive port do at a trap. `code` is the trap's own source line."""
    name = family(kind)
    if name == 'SIGN' and not measured:
        # The AI also says SIGN for signed fields, so look at the PIC before saying that it has no S.
        declared = _DECLARED.search(code)
        if declared is None:
            return UNKNOWN
        if declared[1]:
            name = 'SIGNED FIELD'
    return EXPLAIN.get(name, UNKNOWN)


def family(kind: str) -> str:
    text = kind.upper()
    for word, name in (
        ('SIZE ERROR', 'SIZE ERROR'),
        ('OVERFLOW', 'SIZE OVERFLOW'),
        ('HIGH-ORDER', 'SIZE OVERFLOW'),
        ('REMAINDER', 'DIVIDE REMAINDER'),
        ('TRUNC', 'TRUNCATION'),
        ('ROUND', 'ROUNDED'),
        ('REDEFINES', 'REDEFINES'),
        ('COMP-3', 'COMP-3'),
        ('PACKED', 'COMP-3'),
        ('EDIT', 'EDITED PIC'),
        ('COLUMN', 'COLUMN 73'),
        ('SIGNED', 'SIGNED FIELD'),
        ('SIGN', 'SIGN'),
    ):
        if word in text:
            return name
    return text


@dataclass
class Probe:
    """One trap found in the source, with the program that ignores it."""

    kind: str
    line: int
    lines: set[int]  # every source line this trap is about, to match it with the AI's traps
    variant: str
    uploaded: set[int] = field(default_factory=set)  # 1-based records that trigger it
    generated: set[int] = field(default_factory=set)
    missed: str | None = None  # what the variant prints for the example record
    example: tuple[str, int] | None = None  # ('uploaded' or 'generated', record number)

    @property
    def triggered(self) -> bool:
        return bool(self.uploaded or self.generated)

    def as_trap(self) -> Trap:
        return Trap(self.line, self.kind, 'high' if self.uploaded else 'medium')


def _span(source: list[str], s: Statement, free: bool) -> str:
    end = None if free else 72
    return '\n'.join(line[:end] for line in source[s.line - 1 : s.last_line])


def _with(source: list[str], s: Statement, text: str) -> str:
    return '\n'.join([*source[: s.line - 1], text, *source[s.last_line :]])


def _add_rounded(text: str, verb: str) -> str | None:
    pattern = r'(\bCOMPUTE\s+[\w-]+(?:\s*\([^)]*\))?)(\s*=)' if verb == 'COMPUTE' else r'(\bGIVING\s+[\w-]+)()'
    m = re.search(pattern, text, re.IGNORECASE)
    if not m:
        return None
    # On lines of their own, so nothing is pushed past column 72.
    rest = text[m.end() :]
    first, newline, others = rest.partition('\n')
    return f'{text[: m.end(1)]}\n           ROUNDED{m.group(2)}\n           {first.strip()}{newline}{others}'


def find_probes(source: str, flow: Flow) -> list[Probe]:
    lines = source.split('\n')
    free = is_free_format(source)
    probes: list[Probe] = []
    for s in flow.statements:
        if s.verb not in ARITHMETIC:
            continue
        span = set(range(s.line, s.last_line + 1))
        text = _span(lines, s, free)
        if 'ROUNDED' in s.words:
            variant = re.sub(r'\bROUNDED\b', '       ', text, flags=re.IGNORECASE)
            probes.append(Probe('ROUNDED', s.line, span, _with(lines, s, variant)))
        elif s.verb == 'COMPUTE' and {'*', '/', '**'} & set(s.words) or 'GIVING' in s.words and s.verb != 'ADD':
            changed = _add_rounded(text, s.verb)
            if changed:
                probes.append(Probe('TRUNCATION', s.line, span, _with(lines, s, changed)))

    stores: dict[str, list[Statement]] = {}
    for s in flow.statements:
        if s.verb in ARITHMETIC or (s.verb == 'MOVE' and s.sources):
            for name in s.targets:
                stores.setdefault(name, []).append(s)
    in_storage = False
    for number, code in code_lines(source):
        upper = code.upper()
        if 'PROCEDURE DIVISION' in ' '.join(upper.split()):
            break
        in_storage = in_storage or 'WORKING-STORAGE' in upper
        raw = lines[number - 1]
        prefix = '' if free else raw[:7]
        m = _PIC.match(raw[len(prefix) :])
        if not (in_storage and m and m['name'].upper() in stores):
            continue
        used = sorted(stores[m['name'].upper()], key=lambda s: (s.verb not in ARITHMETIC, s.line))
        about = {number, *(n for s in used for n in range(s.line, s.last_line + 1))}
        digits = int(m['n']) if m['n'] else len(m['int'])
        rest, after = m['rest'] or '', raw[len(prefix) + m.end() :]
        size_error = any('SIZE' in _span(lines, s, free).upper().split() for s in used)

        def changed_pic(sign: str, integer: str) -> str | None:
            line = f'{prefix}{m["head"]}{sign}{integer}{rest}{after}'  # noqa: B023
            if not free and len(line.rstrip()) > 72:
                return None
            return '\n'.join([*lines[: number - 1], line, *lines[number:]])  # noqa: B023

        wide = changed_pic(m['sign'], f'9({min(digits + 3, 12)})') if digits < 12 else None
        if wide:
            probes.append(Probe('SIZE ERROR' if size_error else 'SIZE OVERFLOW', used[0].line, about, wide))
        if not m['sign']:
            signed = changed_pic('S', m['int'])
            if signed:
                probes.append(Probe('SIGN', used[0].line, about, signed))
    return probes[:MAX_PROBES]


def match(trap: Trap, probes: list[Probe]) -> Probe | None:
    """The probe that measures a trap named by the AI, if there is one."""
    same = [p for p in probes if family(p.kind) == family(trap.type) and trap.line in p.lines]
    return max(same, key=lambda p: (p.triggered, p.line == trap.line, len(p.uploaded)), default=None)


def with_scanned(traps: list[Trap], probes: list[Probe]) -> list[Trap]:
    """The AI's traps plus the triggered ones it did not name, for the porting prompts."""
    named = [match(t, probes) for t in traps]
    return traps + [p.as_trap() for p in probes if p.triggered and not any(p is n for n in named)]


def traps_first(mismatches: list[Mismatch], triggers: list[set[int]]) -> list[Mismatch]:
    """Orders failures so repair sees one record of every trap, rarest trap first, before any repeats."""
    failing = dict.fromkeys(m.record for m in mismatches)
    groups = [[n for n in failing if n in t] for t in sorted(triggers, key=len) if t]
    order = [n for row in zip_longest(*groups) for n in row if n is not None]
    rank = {n: i for i, n in enumerate(dict.fromkeys([*order, *failing]))}
    return sorted(mismatches, key=lambda m: rank[m.record])


class TrapScanner:
    def __init__(self, source: str, flow: Flow, settings: Settings, budget_seconds: float = 15.0) -> None:
        self.source, self.settings = source, settings
        self.deadline = time.monotonic() + budget_seconds
        self.probes = find_probes(source, flow)

    def _run(self, source: str, records: list[str]) -> list[str] | None:
        if time.monotonic() > self.deadline:
            return None
        with tempfile.TemporaryDirectory(dir=self.settings.work_dir) as tmp:
            path = Path(tmp) / 'input.txt'
            path.write_text('\n'.join(records) + '\n', encoding='utf-8', newline='\n')
            try:
                lines = CobolProgram(source, self.settings).run(path, timeout=RUN_TIMEOUT)
            except (ApiError, OSError):
                return None  # this variant does not compile or cannot process the records
        return lines if len(lines) == len(records) else None

    def _triggers(self, probes: list[Probe], records: list[str], expected: list[str]) -> list[dict[int, str]]:
        """For each probe: record number -> what a port that misses the trap prints."""

        def one(probe: Probe) -> dict[int, str]:
            lines = self._run(probe.variant, records)
            if lines is None:
                return {}
            return {m.record: lines[m.record - 1] for m in compare(records, expected, lines).mismatches}

        with ThreadPoolExecutor(4) as pool:
            return list(pool.map(one, probes))

    def scan_uploaded(self, records: list[str], expected: list[str]) -> None:
        for probe, found in zip(self.probes, self._triggers(self.probes, records, expected), strict=True):
            if found:
                first = min(found)
                probe.uploaded, probe.example, probe.missed = set(found), ('uploaded', first), found[first]

    def inputs_for_quiet_traps(self, tried: list[str]) -> list[str]:
        """Inputs that trigger the traps the uploaded data never does."""
        quiet = [p for p in self.probes if not p.uploaded]
        tried = tried[:MAX_TRIED]
        expected = self._run(self.source, tried) if quiet and tried else None
        if expected is None:
            return []
        chosen = []
        for found in self._triggers(quiet, tried, expected):
            if found:
                chosen.append(tried[min(found) - 1])
        return list(dict.fromkeys(chosen))

    def scan_generated(self, records: list[str], expected: list[str]) -> None:
        for probe, found in zip(self.probes, self._triggers(self.probes, records, expected), strict=True):
            probe.generated = set(found)
            if found and probe.example is None:
                first = min(found)
                probe.example, probe.missed = ('generated', first), found[first]
