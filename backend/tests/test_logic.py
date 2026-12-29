"""Branch coverage, boundary inputs, rule mapping, and feeding boundary failures into repair."""

import ast
import json
from pathlib import Path

import pytest

from app.ai.fake import FakeModernizer
from app.ai.interface import Rule, Translation
from app.cobol_flow import read_flow
from app.config import BACKEND_DIR, settings
from app.coverage import branch_hits, build_plan
from app.logic import find_python
from app.models import LogicReport
from app.parity import compare
from app.pipeline import GeneratedTests, cobol_outputs, repair_loop
from app.runners.port import run_port

from .test_api import assert_error, client, needs_cobc, upload, wait_for

SAMPLES = sorted(p.parent.name for p in settings.samples_dir.glob('*/program.cbl'))
NEW = Path(__file__).parent / 'programs'


def load(folder: Path) -> tuple[str, list[str]]:
    return (folder / 'program.cbl').read_text(encoding='utf-8'), (folder / 'input.txt').read_text().splitlines()


def test_flow_finds_branches_and_output_fields():
    flow = read_flow(load(settings.samples_dir / 'cheque')[0])
    assert [d.kind for d in flow.decisions] == ['EVALUATE', 'IF', 'IF', 'IF']
    assert [b.label for b in flow.decisions[0].branches] == ['WHEN "F"', 'WHEN "S"', 'WHEN OTHER']
    assert set(flow.outputs) == {'CHEQUE', 'PENALTY', 'GST', 'BALANCE'}
    gst = next(s for s in flow.statements if s.verb == 'COMPUTE' and 'WS-GST' in s.targets)
    assert flow.fields_for([gst.line]) == ['GST', 'BALANCE']  # GST does not change the penalty


def test_a_rule_that_only_starts_a_paragraph_is_followed_into_it():
    source, records = load(settings.samples_dir / 'cardint')
    flow = read_flow(source)
    line = next(n for n, text in enumerate(source.split('\n'), 1) if 'IF DIS-INT-RATE NOT = 0' in text)
    assert flow.fields_for([line, line + 1, line + 2]) == ['INTEREST', 'ACCT-INTEREST', 'UPDATED-BALANCE']
    read = next(s.line for s in flow.statements if s.verb == 'READ')
    assert flow.fields_for([read]) == []  # sets no output, and starts nothing that does
    names = [name for name, _ in flow.paragraphs]
    assert names[0] == '1000-TCATBALF-GET-NEXT' and len(names) == 5


@needs_cobc
@pytest.mark.parametrize('name', SAMPLES)
def test_reference_ports_pass_the_generated_tests(name, tmp_path):
    folder = settings.samples_dir / name
    source, records = load(folder)
    plan = build_plan(source, records, settings)
    hits = branch_hits(plan.uploaded + plan.generated + plan.closing)
    missed = [
        (d.condition, b.label)
        for i, d in enumerate(plan.flow.decisions)
        for n, b in enumerate(d.branches)
        if (i, n) not in hits
    ]
    unreachable = {
        'minbal': [('WS-FEE > WS-CAP', 'true')],  # 6% of the largest shortfall is exactly the cap
        # AWS CardDemo's loop stops at the end of the file before this ELSE can update the last account.
        'cardint': [("END-OF-FILE = 'N'", 'false (ELSE)')],
    }
    assert missed == unreachable.get(name, [])
    assert plan.records and len(plan.records) == len(plan.expected)
    path = tmp_path / 'generated.txt'
    path.write_text('\n'.join(plan.records) + '\n', newline='\n')
    for target, file in (('python', 'reference.py'), ('java', 'reference.java')):
        if target == 'java' and not (settings.java and settings.javac):
            continue
        run = run_port((folder / file).read_text(encoding='utf-8'), path, settings, target)
        assert compare(plan.records, plan.expected, run.lines, run.error).mismatches == [], target


@needs_cobc
def test_an_input_that_loops_forever_is_left_out():
    source, records = load(NEW / 'locker')  # 99 months late never ends: PIC 99 cannot exceed 99
    plan = build_plan(source, records, settings)
    assert all(b.records for b in plan.boundaries)
    assert not any(r[7:9] == '99' for r in plan.records)


@needs_cobc
def test_a_bug_only_at_the_boundary_is_found_and_repaired(tmp_path):
    folder = settings.samples_dir / 'atm'
    source, records = load(folder)
    records = [r for r in records if int(r[16:23]) != int(r[7:16])]  # never withdraws the exact balance
    input_path = tmp_path / 'input.txt'
    input_path.write_text('\n'.join(records) + '\n', newline='\n')
    expected = cobol_outputs(source, input_path, settings)
    plan = build_plan(source, records, settings)
    path = tmp_path / 'generated.txt'
    path.write_text('\n'.join(plan.records) + '\n', newline='\n')
    seen = []

    class OffByOne(FakeModernizer):
        def translate(self, cobol_source, analysis):
            code = (folder / 'reference.py').read_text(encoding='utf-8')
            assert 'amount > balance' in code
            return Translation(code.replace('amount > balance', 'amount >= balance'))

        def repair(self, cobol_source, analysis, previous_code, mismatches):
            seen.extend(mismatches)
            return super().repair(cobol_source, analysis, previous_code, mismatches)

    def loop(tests):
        return repair_loop(source, records, input_path, expected, OffByOne(), settings, 3, tests=tests)

    assert len(loop(None).attempts) == 1  # the uploaded data alone does not notice
    result = loop(GeneratedTests(plan.records, plan.expected, path))
    assert [a.status for a in result.attempts] == ['failed', 'passed']
    assert seen and all(int(m.input_record[16:23]) == int(m.input_record[7:16]) for m in seen)


def test_rules_are_matched_to_python_lines():
    folder = settings.samples_dir / 'cheque'
    source, _ = load(folder)
    code = (folder / 'reference.py').read_text(encoding='utf-8')
    line = next(n for n, text in enumerate(source.split('\n'), 1) if '25 / 10000' in text)
    lines, function = find_python(Rule('r1', 'penalty', [line], False), source, code, read_flow(source))
    assert function == 'run'
    assert any('10000' in code.split('\n')[n - 1] for n in lines)
    assert ast.parse(code)
    assert find_python(Rule('r2', '', [], False), source, code, read_flow(source)) == ([], None)


@needs_cobc
def test_card_interest_never_updates_the_last_account():
    folder = settings.samples_dir / 'cardint'
    source, records = load(folder)
    lines = cobol_outputs(source, folder / 'input.txt', settings)
    updated = {line.split('UPDATED-ACCT=')[1][:11].strip() for line in lines} - {'NONE'}
    assert {r[:11] for r in records} - updated == {records[-1][:11]}


@needs_cobc
def test_branches_run_after_the_last_record_count_as_exercised():
    source = (settings.samples_dir / 'cardint' / 'program.cbl').read_text(encoding='utf-8')
    records = load(settings.samples_dir / 'cardint')[1][:5]
    plan = build_plan(source, records, settings, budget_seconds=5)
    end = next(
        i
        for i, d in enumerate(plan.flow.decisions)
        if d.condition == "END-OF-FILE = 'N'" and d.branches[1].first is None
    )
    assert 1 not in {b for i, b in branch_hits(plan.uploaded) if i == end}
    assert (end, 1) in branch_hits(plan.closing)


@needs_cobc
def test_logic_endpoint():
    job = wait_for(upload().json()['job_id'])
    body = client.get(f'/api/v1/jobs/{job["job_id"]}/logic').json()
    assert body['branches_covered'] == body['branches_total'] == len(body['branches'])
    assert [r['id'] for r in body['rules']] == [r['id'] for r in job['rules']]
    assert all(r['status'] == 'passed' and r['records'] and r['fields'] and r['python_lines'] for r in body['rules'])
    assert all(b['status'] == 'passed' and len(b['inputs']) == 2 for b in body['boundaries'])
    assert body['generated']['matched'] == body['generated']['records'] == job['generated_parity']['records']
    assert_error(client.get('/api/v1/jobs/j_nope/logic'), 404, 'NOT_FOUND')


def test_contract_fixture_is_valid():
    path = BACKEND_DIR.parent / 'contract' / 'fixtures' / 'logic.json'
    LogicReport.model_validate(json.loads(path.read_text(encoding='utf-8')))
