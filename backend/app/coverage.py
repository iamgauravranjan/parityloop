"""Measures which COBOL branches each record takes, and generates inputs for the rest.

Coverage is measured, not estimated: the original program is compiled with GnuCOBOL's
statement trace, and the trace shows what each record executed. Generated inputs are found by
trying values in the program's own input fields:
- single-field changes and random combinations, kept when they reach a new branch;
- for each numeric comparison, a search for the two closest values of an input field that go
  different ways, which gives both sides of the boundary even when it tests a computed value.
The seed is fixed, so the same program and input give the same tests.
"""

from __future__ import annotations

import random
import re
import tempfile
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path

from .cobol_flow import Decision, Flow, read_flow
from .cobol_source import DataItem, InputFile, code_lines
from .config import Settings
from .errors import ApiError
from .runners.cobol import CobolProgram
from .traps import Probe, TrapScanner

MAX_MEASURED = 500  # of the uploaded records; the report says so when there are more
MAX_GENERATED = 150
BATCH = 60
TRIAL_TIMEOUT = 4.0  # seconds for one batch of trial inputs; some values make a COBOL program loop forever
NEGATIVE_DIGITS = 'pqrstuvwxy'

Taken = dict[int, set[int]]  # decision index -> branch indexes this record took


@dataclass
class RecordTrace:
    taken: Taken = field(default_factory=lambda: defaultdict(set))
    lines: set[int] = field(default_factory=set)


@dataclass
class Boundary:
    decision: int
    branch: int
    records: tuple[int, int] | None = None  # 1-based numbers in the generated file


@dataclass
class TestPlan:
    """What was measured on the uploaded records, plus the generated tests."""

    __test__ = False  # not a pytest class

    flow: Flow
    measured: int
    uploaded: list[RecordTrace]
    records: list[str] = field(default_factory=list)
    expected: list[str] = field(default_factory=list)
    generated: list[RecordTrace] = field(default_factory=list)
    boundaries: list[Boundary] = field(default_factory=list)
    tried: list[str] = field(default_factory=list)  # inputs the COBOL accepted while searching
    traps: list[Probe] = field(default_factory=list)
    closing: list[RecordTrace] = field(default_factory=list)  # what ran after the last record, one per run
    note: str | None = None


class Tracer:
    def __init__(self, source: str, flow: Flow, settings: Settings) -> None:
        self.program = CobolProgram(source, settings, trace=True)
        self.flow = flow
        self.settings = settings
        self.closing = RecordTrace()  # what the last run did after its last record
        self.by_event: dict[tuple[int, str], list[int]] = defaultdict(list)
        for index, d in enumerate(flow.decisions):
            self.by_event[(d.line, d.kind)].append(index)

    def run(self, records: list[str], timeout: float | None = None) -> tuple[list[str], list[RecordTrace]]:
        with tempfile.TemporaryDirectory(dir=self.settings.work_dir) as tmp:
            path = Path(tmp) / 'input.txt'
            path.write_text('\n'.join(records) + '\n', encoding='utf-8', newline='\n')
            trace = Path(tmp) / 'trace.txt'
            lines = self.program.run(path, trace_to=trace, timeout=timeout)
            if len(lines) != len(records):
                raise ApiError('INVALID_INPUT', 'The COBOL did not print one line per generated record.')
            with trace.open(encoding='utf-8', errors='replace') as events:
                traces = self._read(events)
        # The READ that finds the end of the file starts one more trace.
        self.closing = traces[len(records)] if len(traces) > len(records) else RecordTrace()
        return lines, (traces + [RecordTrace() for _ in records])[: len(records)]

    def _read(self, events) -> list[RecordTrace]:
        traces: list[RecordTrace] = []
        waiting: list[int] = []  # decisions whose next statement decides the branch
        for event in events:
            number, bar, name = event.partition('|')
            if not bar or not number.strip().isdigit() or ':' in name:
                continue
            verb = name.split()[0] if name.strip() else ''
            line = int(number)
            if verb == 'WHEN':
                continue
            if waiting and traces:
                self._decide(waiting.pop(), (line, verb), traces[-1])
            waiting.clear()
            if verb == 'READ':
                traces.append(RecordTrace())
            if not traces:
                continue
            traces[-1].lines.add(line)
            here = self.by_event.get((line, verb))
            if here:
                waiting.append(here[0])
        return traces

    def _decide(self, index: int, event: tuple[int, str], trace: RecordTrace) -> None:
        branches = self.flow.decisions[index].branches
        fallback = next((n for n, b in enumerate(branches) if b.first is None), None)
        chosen = next((n for n, b in enumerate(branches) if b.first == event), fallback)
        if chosen is not None:
            trace.taken[index].add(chosen)


class Field:
    """Reads and writes one input field as text; numeric fields as whole numbers of their last digit."""

    def __init__(self, item: DataItem, literals: list[str], observed: list[str]) -> None:
        self.item = item
        self.digits = item.length - (1 if item.separate else 0)
        self.scale = len(re.sub(r'.*?V', '', _expand(item.pic))) if 'V' in item.pic else 0
        self.numeric = item.numeric and 'P' not in item.pic
        self.sign_first = item.separate and any(v[:1] in '+-' for v in observed)
        self.pool = self._numbers(literals, observed) if self.numeric else self._texts(literals, observed)

    def _numbers(self, literals: list[str], observed: list[str]) -> list[str]:
        top = 10**self.digits - 1
        values = {0, 1, top}
        for text in literals:
            if re.fullmatch(r'\d+(\.\d+)?', text):
                scaled = Decimal(text).scaleb(self.scale)
                if scaled == scaled.to_integral_value():
                    values |= {int(scaled) - 1, int(scaled), int(scaled) + 1}
        values |= {v for v in (self.number(t) for t in observed[:6]) if v is not None}
        if self.item.signed:
            values |= {-1, -top}
        return [self.text(v) for v in sorted(values) if abs(v) <= top and (v >= 0 or self.item.signed)]

    def _texts(self, literals: list[str], observed: list[str]) -> list[str]:
        quoted = [t[1:-1] for t in literals if t[0] in '"\'']
        fits = [t.ljust(self.item.length) for t in quoted if 0 < len(t.strip()) <= self.item.length and '=' not in t]
        return list(dict.fromkeys(fits[:15] + observed[:4] + ['?' * self.item.length]))

    def number(self, text: str) -> int | None:
        negative = '-' in text
        text = text.replace('+', '').replace('-', '')
        if text[-1:] in NEGATIVE_DIGITS and text[-1:]:
            text, negative = text[:-1] + str(NEGATIVE_DIGITS.index(text[-1])), True
        text = text.strip()
        return (-int(text) if negative else int(text)) if text.isdigit() else None

    def text(self, value: int) -> str:
        digits = str(abs(value)).zfill(self.digits)
        if self.item.separate:
            sign = '-' if value < 0 else '+'
            return sign + digits if self.sign_first else digits + sign
        return digits[:-1] + NEGATIVE_DIGITS[int(digits[-1])] if value < 0 else digits

    def get(self, record: str) -> str:
        return record[self.item.start : self.item.start + self.item.length]

    def put(self, record: str, text: str) -> str:
        return record[: self.item.start] + text + record[self.item.start + self.item.length :]


def _expand(pic: str) -> str:
    return re.sub(r'(.)\((\d+)\)', lambda m: m.group(1) * int(m.group(2)), pic)


def _literals(source: str) -> list[str]:
    text = '\n'.join(line for _, line in code_lines(source))
    text = re.sub(r'\bPIC(?:TURE)?\s+(?:IS\s+)?\S+', ' ', text, flags=re.IGNORECASE)
    return list(dict.fromkeys(re.findall(r'"[^"]*"|\'[^\']*\'|(?<![\w-])\d+(?:\.\d+)?(?![\w-])', text)))


def _fields(source: str, info: InputFile, records: list[str]) -> list[Field]:
    literals = _literals(source)
    fields = []
    for item in info.items:
        if item.overlaid or (item.numeric and item.leading and not item.separate):
            continue
        step = max(1, len(records) // 6)
        observed = [r[item.start : item.start + item.length] for r in records[::step]]
        fields.append(Field(item, literals, list(dict.fromkeys(observed))))
    return fields


class _Search:
    def __init__(self, tracer: Tracer, fields: list[Field], bases: list[str], deadline: float) -> None:
        self.tracer, self.fields, self.bases, self.deadline = tracer, fields, bases, deadline
        self.seen: dict[str, RecordTrace] = {}
        self.refused: set[str] = set()

    def out_of_time(self) -> bool:
        return time.monotonic() > self.deadline

    def trace(self, records: list[str]) -> None:
        fresh = [r for r in dict.fromkeys(records) if r not in self.seen and r not in self.refused]
        batches = [fresh[n : n + BATCH] for n in range(0, len(fresh), BATCH)]
        while batches and not self.out_of_time():
            with ThreadPoolExecutor(4) as pool:
                results = list(pool.map(self._try, batches))
            failed = [batch for batch, traces in zip(batches, results, strict=True) if traces is None]
            for batch, traces in zip(batches, results, strict=True):
                if traces is not None:
                    self.seen.update(zip(batch, traces, strict=True))
            # One value the COBOL cannot process stops its whole batch: split to find it, and leave it out.
            self.refused.update(batch[0] for batch in failed if len(batch) == 1)
            batches = [
                b[n : n + size]
                for b in failed
                if len(b) > 1
                for size in [-(-len(b) // 6)]
                for n in range(0, len(b), size)
            ]

    def _try(self, batch: list[str]) -> list[RecordTrace] | None:
        if self.out_of_time():
            return None
        try:
            return self.tracer.run(batch, TRIAL_TIMEOUT)[1]
        except ApiError:
            return None

    def missing(self, covered: set[tuple[int, int]]) -> set[tuple[int, int]]:
        return {
            (i, b) for i, d in enumerate(self.tracer.flow.decisions) if d.measurable for b in range(len(d.branches))
        } - covered

    def branch_inputs(self, covered: set[tuple[int, int]], rng: random.Random) -> list[str]:
        """Records that reach branches the uploaded data never took."""
        chosen: list[str] = []
        self.trace([f.put(base, v) for base in self.bases for f in self.fields for v in f.pool])
        for f in self.fields:  # do not combine values that already failed on their own
            f.pool = [v for v in f.pool if not any(f.put(base, v) in self.refused for base in self.bases)]
        for _ in range(4):
            for record, trace in self.seen.items():
                new = {(i, b) for i, taken in trace.taken.items() for b in taken} & self.missing(covered)
                if new:
                    chosen.append(record)
                    covered |= new
            if not self.missing(covered) or self.out_of_time():
                break
            mixed = []
            for _ in range(2 * BATCH):
                record = rng.choice(self.bases)
                for f in rng.sample(self.fields, rng.randint(1, len(self.fields))):
                    record = f.put(record, rng.choice(f.pool))
                mixed.append(record)
            self.trace(mixed)
        return chosen

    def boundary_pair(self, targets: list[tuple[int, int]]) -> dict[tuple[int, int], tuple[str, str]]:
        """For each (decision, branch): the closest two inputs where one takes it and the other does not."""
        spans: dict[tuple[int, int], tuple[Field, str, int, int]] = {}
        for target in targets:
            best = None
            for base in [*self.bases, *list(self.seen)[-40:]]:
                for f in self.fields:
                    if not f.numeric:
                        continue
                    points = []
                    for text in dict.fromkeys([*f.pool, f.get(base)]):
                        side = self.side(f.put(base, text), target)
                        value = f.number(text)
                        if side is not None and value is not None:
                            points.append((value, side))
                    points.sort()
                    for (a, side_a), (b, side_b) in zip(points, points[1:], strict=False):
                        if side_a != side_b and (best is None or b - a < best[3] - best[2]):
                            best = (f, base, a, b)
            if best:
                spans[target] = best
        while not self.out_of_time():
            wide = {t: s for t, s in spans.items() if s[3] - s[2] > 1}
            if not wide:
                break
            tries = {
                t: sorted({a + (b - a) * k // 9 for k in range(1, 9)} - {a, b}) for t, (_, _, a, b) in wide.items()
            }
            self.trace([wide[t][0].put(wide[t][1], wide[t][0].text(v)) for t, vs in tries.items() for v in vs])
            for t, (f, base, a, b) in wide.items():
                points = [(v, self.side(f.put(base, f.text(v)), t)) for v in [a, *tries[t], b]]
                known = [(v, s) for v, s in points if s is not None]
                pair = next(((p, q) for p, q in zip(known, known[1:], strict=False) if p[1] != q[1]), None)
                if pair is None or pair[1][0] - pair[0][0] >= b - a:
                    del spans[t]  # the search stopped narrowing; do not report a boundary we did not reach
                else:
                    spans[t] = (f, base, pair[0][0], pair[1][0])
        return {
            t: (f.put(base, f.text(a)), f.put(base, f.text(b))) for t, (f, base, a, b) in spans.items() if b - a <= 1
        }

    def side(self, record: str, target: tuple[int, int]) -> bool | None:
        trace = self.seen.get(record)
        taken = trace.taken.get(target[0]) if trace else None
        return None if not taken else target[1] in taken


def branch_hits(traces: list[RecordTrace]) -> set[tuple[int, int]]:
    return {(i, b) for t in traces for i, taken in t.taken.items() for b in taken}


def build_plan(source: str, records: list[str], settings: Settings, budget_seconds: float = 25.0) -> TestPlan:
    started = time.monotonic()
    flow = read_flow(source)
    tracer = Tracer(source, flow, settings)
    sample = records[:MAX_MEASURED]
    _, uploaded = tracer.run(sample)
    plan = TestPlan(flow, len(sample), uploaded, closing=[tracer.closing])
    if len(records) > len(sample):
        plan.note = f'Coverage was measured on the first {len(sample)} of {len(records)} uploaded records.'
    plan.boundaries = [
        Boundary(i, b)
        for i, d in enumerate(flow.decisions)
        if d.measurable
        for b in range(len(d.branches))
        if d.boundary(b)
        and not (d.kind == 'IF' and b == 1)
        and d.branches[b].label != 'no WHEN matches'
        and 'OTHER' not in d.branches[b].label.split()
    ]
    if not flow.decisions:
        plan.note = 'This program has no IF or EVALUATE, so there are no branches to cover.'
    fields = _fields(source, tracer.program.file, records)
    if not fields:
        plan.note = 'No test inputs were generated, because the input record layout could not be read.'
        return plan

    rng = random.Random('parityloop')
    bases = _bases(sample, uploaded)
    search = _Search(tracer, fields, bases, started + budget_seconds)
    search.seen.update(zip(sample, uploaded, strict=True))
    chosen = search.branch_inputs(branch_hits([*uploaded, *plan.closing]), rng)
    pairs = search.boundary_pair([(b.decision, b.branch) for b in plan.boundaries])
    plan.tried = [r for r in search.seen if r not in set(sample)]
    ordered = list(dict.fromkeys([r for pair in pairs.values() for r in pair] + chosen))[:MAX_GENERATED]
    if not ordered:
        return plan
    try:
        plan.expected, plan.generated = tracer.run(ordered)
        plan.closing.append(tracer.closing)
    except ApiError:
        plan.note = 'The generated inputs could not be run together, so only the uploaded records were used.'
        return plan
    plan.records = ordered
    place = {record: n for n, record in enumerate(ordered)}
    for b in plan.boundaries:
        pair = pairs.get((b.decision, b.branch))
        if pair and pair[0] in place and pair[1] in place:
            low, high = place[pair[0]], place[pair[1]]
            # Checked again in the final file: a program that carries state may behave differently there.
            sides = [b.branch in plan.generated[n].taken.get(b.decision, set()) for n in (low, high)]
            reached = all(plan.generated[n].taken.get(b.decision) for n in (low, high))
            if reached and sides[0] != sides[1]:
                b.records = (low + 1, high + 1)
    return plan


def scan_traps(plan: TestPlan, source: str, records: list[str], expected: list[str], settings: Settings) -> None:
    """Measures which records trigger each COBOL trap, and adds an input for each trap no record triggers."""
    scanner = TrapScanner(source, plan.flow, settings)
    scanner.scan_uploaded(records, expected)
    extra = [r for r in scanner.inputs_for_quiet_traps(plan.tried) if r not in plan.records]
    if extra:
        tests = plan.records + extra
        try:
            tracer = Tracer(source, plan.flow, settings)
            lines, traces = tracer.run(tests)
            plan.closing.append(tracer.closing)
            plan.records, plan.expected, plan.generated = tests, lines, traces
        except ApiError:
            pass  # keep the tests that already work
    if plan.records:
        scanner.scan_generated(plan.records, plan.expected)
    plan.traps = scanner.probes


def _bases(records: list[str], traces: list[RecordTrace]) -> list[str]:
    """A few uploaded records that together take as many branches as possible."""
    chosen: list[str] = []
    covered: set[tuple[int, int]] = set()
    pairs = [(r, branch_hits([t])) for r, t in zip(records, traces, strict=True)]
    while len(chosen) < 4 and pairs:
        record, hits = max(pairs, key=lambda p: len(p[1] - covered))
        if chosen and not hits - covered:
            break
        chosen.append(record)
        covered |= hits
    return chosen


def describe(decision: Decision) -> str:
    return f'{decision.kind} {decision.condition}'
