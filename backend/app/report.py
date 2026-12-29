"""The verification report of one run, as JSON and as one printable HTML page."""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime
from html import escape
from typing import Any

from .models import Job, LogicReport, RunOutputs


def _sha(text: str | None) -> str | None:
    return hashlib.sha256(text.encode('utf-8')).hexdigest() if text else None


def statement(job: Job) -> str:
    parity = job.parity
    if parity is None:
        return 'Nothing was verified in this run.'
    if parity.matched == parity.records:
        return f'Verified on {parity.records} test inputs; not a proof of equivalence.'
    return f'{parity.matched} of {parity.records} test inputs matched; not a proof of equivalence.'


def build_report(job: Job, outputs: RunOutputs | None, logic: LogicReport | None) -> dict[str, Any]:
    review = job.review
    edited = review.edited_code if review else None
    java = job.java
    files = job.source_files

    def parity(p) -> dict | None:
        return {'records': p.records, 'matched': p.matched} if p else None

    return {
        'statement': statement(job),
        'generated_at': datetime.now(UTC).isoformat(timespec='seconds').replace('+00:00', 'Z'),
        'run': {'job_id': job.job_id, 'started_at': job.created_at, 'started_by': job.created_by, 'model': job.model},
        'cached': job.cached.model_dump() if job.cached else None,
        'fallback': {
            'python': job.fallback.model_dump() if job.fallback else None,
            'java': java.fallback.model_dump() if java and java.fallback else None,
        },
        'program': {
            'file': files.cobol_name if files else None,
            'sha256': files.cobol_sha256 if files else _sha(job.cobol_source),
        },
        'input': {'file': files.input_name if files else None, 'sha256': files.input_sha256 if files else None},
        'results': {
            'python': {
                'uploaded': parity(job.parity),
                'generated': parity(job.generated_parity),
                'sha256': _sha(job.python_code),
            },
            'java': {
                'status': java.status,
                'uploaded': parity(java.parity),
                'generated': parity(java.generated_parity),
                'sha256': _sha(java.java_code),
                'error': java.error.error.message if java.error else None,
            }
            if java
            else None,
        },
        'reviewer': {
            'decision': review.state if review else 'pending',
            'decided_at': review.decided_at if review else None,
            'decided_by': review.decided_by if review else None,
            'edited_code_sha256': _sha(edited),
        },
        'money_impact': job.money_impact.model_dump() if job.money_impact else None,
        'attempts': {
            'python': [a.model_dump(exclude={'python_code', 'java_code'}) for a in job.attempts or []],
            'java': [a.model_dump(exclude={'python_code', 'java_code'}) for a in (java.attempts if java else []) or []],
        },
        'rules': [r.model_dump() for r in job.rules or []],
        'logic': logic.model_dump(exclude={'generated'}) if logic else None,
        'records': [r.model_dump() for r in outputs.rows] if outputs else [],
        'generated_tests': [r.model_dump() for r in logic.generated.rows] if logic and logic.generated else [],
        'code': {
            'python': edited or job.python_code,
            'java': java.java_code if java else None,
            'python_edited_by_reviewer': bool(edited),
        },
    }


def _cell(value: Any) -> str:
    if value is None or value == '':
        return '-'
    if isinstance(value, bool):
        return 'yes' if value else 'no'
    if isinstance(value, list):
        return escape(', '.join(map(str, value))) or '-'
    return escape(str(value))


def _table(heads: list[str], rows: list[list[Any]], mono: tuple[int, ...] = ()) -> str:
    if not rows:
        return '<p>None.</p>'
    body = ''.join(
        '<tr>' + ''.join(f'<td{" class=m" if i in mono else ""}>{_cell(v)}</td>' for i, v in enumerate(row)) + '</tr>'
        for row in rows
    )
    return (
        f'<table><thead><tr>{"".join(f"<th>{escape(h)}</th>" for h in heads)}</tr></thead><tbody>{body}</tbody></table>'
    )


def _matched(p: dict | None) -> str:
    return f'{p["matched"]} of {p["records"]} matched' if p else 'not run'


STYLE = """
body{font:14px/1.5 system-ui,Segoe UI,sans-serif;color:#0f172a;max-width:1100px;margin:32px auto;padding:0 24px}
h1{font-size:26px;margin:0}h2{font-size:17px;margin:28px 0 8px;break-after:avoid}
.s{font-size:18px;font-weight:600;border:1px solid #cbd5e1;border-radius:8px;padding:12px 16px;margin:16px 0}
.w{background:#fef3c7;border-color:#f59e0b}
table{border-collapse:collapse;width:100%;font-size:12px}
th,td{border:1px solid #cbd5e1;padding:4px 8px;text-align:left;vertical-align:top}
th{background:#f1f5f9}thead{display:table-header-group}tr{break-inside:avoid}
.m,pre{font-family:Consolas,monospace;white-space:pre-wrap;overflow-wrap:anywhere}
pre{font-size:11px;border:1px solid #cbd5e1;padding:12px}
@media print{body{margin:0;max-width:none}button{display:none}}
"""


def render_html(r: dict[str, Any]) -> str:
    logic, money, java, cached = r['logic'], r['money_impact'], r['results']['java'], r['cached']
    python = r['results']['python']
    parts = [f'<h1>ParityLoop verification report</h1><p>Run {_cell(r["run"]["job_id"])}</p>']
    parts.append(f'<p class=s>{_cell(r["statement"])}</p>')
    if cached:
        parts.append(
            f'<p class="s w">CACHED: no live Gemini answer in this run ({_cell(cached["message"])}) '
            f'The port was saved on {_cell(cached["saved_at"])} and was run again on these inputs.</p>'
        )
    for language, fallback in r['fallback'].items():
        if fallback:
            who = (
                'OFFLINE PRACTICE MODE, not Gemini: hand-written sample code'
                if fallback['kind'] == 'offline'
                else f'BACKUP MODEL {_cell(fallback["model"])}'
            )
            parts.append(f'<p class="s w">{language.title()} by {who}. Reason: {_cell(fallback["message"])}</p>')
    summary = [
        ['Program', r['program']['file']],
        ['Program SHA-256', r['program']['sha256']],
        ['Input file', r['input']['file']],
        ['Input SHA-256', r['input']['sha256']],
        ['Model', r['run']['model']],
        ['Started', r['run']['started_at']],
        ['Report made', r['generated_at']],
        ['Python, uploaded inputs', _matched(python['uploaded'])],
        ['Python, generated tests', _matched(python['generated'])],
    ]
    if java:
        summary.append(['Java', java['status'] + (f': {java["error"]}' if java['error'] else '')])
        summary.append(['Java, uploaded inputs', _matched(java['uploaded'])])
        summary.append(['Java, generated tests', _matched(java['generated'])])
    summary.append(['Reviewer decision', r['reviewer']['decision']])
    summary.append(['Decided at', r['reviewer']['decided_at']])
    summary.append(['Decided by (name typed at sign-in)', r['reviewer']['decided_by']])
    parts.append('<h2>Summary</h2>' + _table(['Item', 'Value'], summary, (1,)))
    if r['code']['python_edited_by_reviewer']:
        parts.append(
            '<p>The reviewer edited the Python. The edit was accepted only after it matched the COBOL on every test '
            'input. The record tables below show the Python before the edit.</p>'
        )
    if money:
        parts.append(
            '<h2>Money impact of the first, unrepaired Python</h2>'
            f'<p>Total difference: &#8377;{_cell(money["total"])} over {money["wrong_records"]} wrong records of '
            f'{money["records"]}. Each record counts once, with its largest difference.</p>'
        )
        parts.append(
            _table(
                ['Field', 'Wrong records', 'Total'], [[f['field'], f['records'], f['total']] for f in money['fields']]
            )
        )
    attempts = [[name, a['n'], a['status'], a['tokens'], a['seconds'], a['cost_usd']]
                for name in ('python', 'java') for a in r['attempts'][name]]  # fmt: skip
    parts.append('<h2>Attempts</h2>' + _table(['Target', 'Attempt', 'Result', 'Tokens', 'Seconds', 'USD'], attempts))
    if logic:
        parts.append('<h2>COBOL traps</h2>' + _table(
            ['Line', 'Trap', 'Severity', 'COBOL', 'What COBOL does', 'Uploaded records that trigger it',
             'Generated', 'Final Python'],
            [[t['line'], t['type'], t['severity'], t['code'], t['cobol_does'],
              t['uploaded_records'] if t['measured'] else 'not measured',
              t['generated_records'] if t['measured'] else 'not measured', t['status'].replace('_', ' ')]
             for t in logic['traps']], (3,)))  # fmt: skip
        parts.append(
            '<h2>Branch coverage</h2>'
            f'<p>{logic["branches_covered"]} of {logic["branches_total"]} branches exercised.</p>'
        )
        parts.append(_table(
            ['Line', 'Condition', 'Branch', 'Uploaded', 'Generated', 'Exercised'],
            [[b['line'], b['condition'], b['label'], b['uploaded_records'], b['generated_records'], b['covered']]
             for b in logic['branches']], (1, 2)))  # fmt: skip
        parts.append('<h2>Boundary tests</h2>' + _table(
            ['Line', 'Limit', 'Inputs', 'Result'],
            [[b['line'], b['condition'], b['inputs'], b['status'].replace('_', ' ')] for b in logic['boundaries']],
            (1, 2)))  # fmt: skip
        if logic['note']:
            parts.append(f'<p>{_cell(logic["note"])}</p>')
    checks = {c['id']: c for c in logic['rules']} if logic else {}
    parts.append('<h2>Business rules</h2>' + _table(
        ['Rule', 'Text', 'COBOL lines', 'Needs review', 'Result', 'Records'],
        [[x['id'], x['text'], x['cobol_lines'], x['needs_review'],
          checks.get(x['id'], {}).get('status', '').replace('_', ' '), checks.get(x['id'], {}).get('records')]
         for x in r['rules']]))  # fmt: skip
    for title, rows in (('Uploaded records', r['records']), ('Generated tests', r['generated_tests'])):
        parts.append(f'<h2>{title}</h2>' + _table(
            ['#', 'Input', 'COBOL', 'Python', 'Java', 'Python matches', 'Java matches'],
            [[x['record'], x['input'], x['cobol'], x['python'], x['java'], x['match'], x['java_match']] for x in rows],
            (1, 2, 3, 4)))  # fmt: skip
    for title, code in (('Python', r['code']['python']), ('Java', r['code']['java'])):
        if code:
            parts.append(f'<h2>{title}</h2><pre>{escape(code)}</pre>')
    return (
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        f'<title>ParityLoop report {_cell(r["run"]["job_id"])}</title><style>{STYLE}</style></head><body>'
        '<button onclick="window.print()">Print or save as PDF</button>' + ''.join(parts) + '</body></html>'
    )
