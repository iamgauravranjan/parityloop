"""Logic-to-logic report: rules mapped to code and tested, branch coverage, boundary tests.

The pass/fail of a rule comes from records that really executed its COBOL lines, and only
from the output fields those lines can change. The Python lines of a rule are a suggestion,
matched on shared constants and names, and the report says so.
"""

from __future__ import annotations

import ast
import re
from collections.abc import Iterable
from decimal import Decimal

from .ai.interface import Rule
from .cobol_flow import Flow
from .coverage import RecordTrace, TestPlan, branch_hits
from .models import BoundaryCheck, BranchCheck, LogicReport, RuleCheck, RunOutputs
from .outputs import build_outputs
from .parity import Comparison
from .runners.port import PortRun

COMMON = {Decimal(0), Decimal(1), Decimal(2), Decimal(100)}
MAX_PYTHON_LINES = 6


def failing_fields(comparison: Comparison) -> dict[int, set[str]]:
    fields: dict[int, set[str]] = {}
    for m in comparison.mismatches:
        fields.setdefault(m.record, set()).add(m.field)
    return fields


def _runs_line(flow: Flow, trace: RecordTrace, lines: set[int]) -> bool:
    if any(s.line in trace.lines and any(s.line <= n <= s.last_line for n in lines) for s in flow.statements):
        return True
    return any(flow.decisions[i].branches[b].line in lines for i, taken in trace.taken.items() for b in taken)


def check_rule(
    rule: Rule, flow: Flow, tested: Iterable[tuple[RecordTrace, set[str]]], python_code: str, source: str
) -> RuleCheck:
    lines = set(rule.cobol_lines)
    fields = flow.fields_for(rule.cobol_lines)
    ran = failed = 0
    for trace, wrong in tested:
        if fields and _runs_line(flow, trace, lines):
            ran += 1
            failed += bool(wrong & {*fields, '_'})
    python_lines, function = find_python(rule, source, python_code, flow)
    return RuleCheck(
        id=rule.id,
        cobol_lines=rule.cobol_lines,
        fields=fields,
        python_lines=python_lines,
        python_function=function,
        records=ran,
        failed_records=failed,
        status='not_tested' if not ran else 'failed' if failed else 'passed',
    )


def _numbers(texts: Iterable[str]) -> set[Decimal]:
    return {Decimal(t).normalize() for t in texts} - COMMON


def _words(names: Iterable[str]) -> set[str]:
    parts = {p for name in names for p in re.split(r'[-_]', name.lower())}
    return {p for p in parts if len(p) >= 3 and p.isalpha()}


def _alike(a: set[str], b: set[str]) -> int:
    return sum(any(x.startswith(y) or y.startswith(x) for y in b) for x in a)


def find_python(rule: Rule, source: str, python_code: str, flow: Flow) -> tuple[list[int], str | None]:
    """The Python lines that share the most constants and names with the rule's COBOL lines."""
    cobol = source.split('\n')
    wanted = set(rule.cobol_lines)
    for s in flow.statements:  # a rule may point at only the first line of a long statement
        if any(s.line <= n <= s.last_line for n in rule.cobol_lines):
            wanted.update(range(s.line, s.last_line + 1))
    text = '\n'.join(cobol[n - 1][:72] for n in sorted(wanted) if 0 < n <= len(cobol))
    bare = re.sub(r'"[^"]*"|\'[^\']*\'', ' ', text)
    strings = {s.strip() for s in re.findall(r'"([^"]*)"|\'([^\']*)\'', text) for s in s if s.strip() and '=' not in s}
    numbers = _numbers(re.findall(r'(?<![\w-])\d+(?:\.\d+)?(?![\w-])', bare))
    words = _words(re.findall(r'[A-Za-z][\w]*(?:-[\w]+)+', bare))
    try:
        tree = ast.parse(python_code)
    except (SyntaxError, ValueError):
        return [], None
    functions = [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)]
    scores: dict[int, int] = {}
    for node in ast.walk(tree):
        if not isinstance(node, ast.stmt) or isinstance(
            node, (ast.FunctionDef, ast.ClassDef, ast.Import, ast.ImportFrom)
        ):
            continue
        # Only the header of a compound statement: its body is scored line by line.
        parts = [c for c in ast.iter_child_nodes(node) if not isinstance(c, ast.stmt)]
        inner = [n for p in parts for n in ast.walk(p)]
        if any(isinstance(n, ast.JoinedStr) for n in inner):
            continue  # builds the output line; it names every field
        values = [n.value for n in inner if isinstance(n, ast.Constant)]
        found = _numbers(str(v) for v in values if isinstance(v, int) and not isinstance(v, bool))
        found |= _numbers(v for v in values if isinstance(v, str) and re.fullmatch(r'\d+(\.\d+)?', v))
        texts = {v.strip() for v in values if isinstance(v, str)}
        names = _words(n.id for n in inner if isinstance(n, ast.Name))
        score = 2 * len(numbers & found) + 2 * len(strings & texts) + _alike(words, names)
        if score and 'ROUNDED' in bare.upper() and any(v is True for v in values):
            score += 1  # rounded=True
        if score:
            scores[node.lineno] = max(score, scores.get(node.lineno, 0))
    best = max(scores.values(), default=0)
    if best < 2:
        return [], None
    lines = sorted(n for n, s in scores.items() if s >= max(2, best - 1))[:MAX_PYTHON_LINES]
    around = [f for f in functions if f.lineno <= lines[0] <= (f.end_lineno or f.lineno)]
    return lines, max(around, key=lambda f: f.lineno).name if around else None


def _outputs(plan: TestPlan, python: PortRun | None, java: PortRun | None) -> RunOutputs | None:
    if not plan.records or python is None:
        return None
    return build_outputs(plan.records, plan.expected, python.lines, python.error, java)


def build_report(
    plan: TestPlan,
    rules: list[Rule],
    source: str,
    python_code: str,
    uploaded: Comparison,
    generated: Comparison | None,
    python: PortRun | None,
    java: PortRun | None = None,
) -> LogicReport:
    wrong = failing_fields(uploaded)
    wrong_generated = failing_fields(generated) if generated else {}
    tested = [(t, wrong.get(n, set())) for n, t in enumerate(plan.uploaded, start=1)]
    tested += [(t, wrong_generated.get(n, set())) for n, t in enumerate(plan.generated, start=1)]
    decisions = plan.flow.decisions
    hits = branch_hits([*plan.uploaded, *plan.generated])

    branches = [
        BranchCheck(
            line=b.line,
            condition=f'{d.kind} {d.condition}',
            label=b.label,
            measurable=d.measurable,
            covered=d.measurable and (i, n) in hits,
            uploaded_records=sum(n in t.taken.get(i, ()) for t in plan.uploaded),
            generated_records=sum(n in t.taken.get(i, ()) for t in plan.generated),
        )
        for i, d in enumerate(decisions)
        for n, b in enumerate(d.branches)
    ]
    boundaries = []
    for b in plan.boundaries:
        d = decisions[b.decision]
        status = 'not_found'
        if b.records:
            status = 'failed' if any(r in wrong_generated for r in b.records) else 'passed'
        boundaries.append(
            BoundaryCheck(
                line=d.branches[b.branch].line if d.kind == 'EVALUATE' else d.line,
                condition=f'{d.kind} {d.condition}' if d.kind == 'IF' else d.branches[b.branch].label,
                records=list(b.records) if b.records else [],
                inputs=[plan.records[r - 1] for r in b.records] if b.records else [],
                status=status,  # type: ignore[arg-type]
            )
        )
    return LogicReport(
        rules=[check_rule(r, plan.flow, tested, python_code, source) for r in rules],
        branches_total=sum(b.measurable for b in branches),
        branches_covered=sum(b.covered for b in branches),
        branches=branches,
        boundaries=boundaries,
        generated=_outputs(plan, python, java),
        note=plan.note,
    )
