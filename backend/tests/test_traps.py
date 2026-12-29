"""The trap scanner: which lines hide a money bug, which records trigger it, and did the port pass there."""

import pytest

from app.ai.fake import FakeModernizer
from app.ai.interface import Mismatch, Translation, Trap
from app.cobol_flow import read_flow
from app.config import settings
from app.coverage import build_plan, scan_traps
from app.parity import compare
from app.pipeline import cobol_outputs, repair_loop
from app.runners.port import run_port
from app.traps import EXPLAIN, UNKNOWN, explain, family, find_probes, match, traps_first, with_scanned

from .test_api import client, needs_cobc, upload, wait_for
from .test_logic import NEW, SAMPLES, load


def scanned(folder, tmp_path, records=None):
    source, found = load(folder)
    records = records or found
    path = tmp_path / 'input.txt'
    path.write_text('\n'.join(records) + '\n', newline='\n')
    expected = cobol_outputs(source, path, settings)
    plan = build_plan(source, records, settings)
    scan_traps(plan, source, records, expected, settings)
    return source, records, expected, path, plan


def test_probes_change_only_one_behaviour():
    source, _ = load(settings.samples_dir / 'cheque')
    probes = find_probes(source, read_flow(source))
    rounded = next(p for p in probes if p.kind == 'ROUNDED')
    changed = [(a, b) for a, b in zip(source.split('\n'), rounded.variant.split('\n'), strict=True) if a != b]
    assert len(changed) == 1 and 'ROUNDED' in changed[0][0] and 'ROUNDED' not in changed[0][1]
    assert all(len(line) <= 72 or line in source for p in probes for line in p.variant.split('\n'))
    assert {family(p.kind) for p in probes} <= set(EXPLAIN)


@needs_cobc
def test_finds_the_one_record_where_cobol_drops_a_digit(tmp_path):
    _, records, expected, _, plan = scanned(settings.samples_dir / 'cheque', tmp_path)
    overflow = next(p for p in plan.traps if p.kind == 'SIZE OVERFLOW' and p.triggered)
    assert overflow.example == ('uploaded', min(overflow.uploaded))
    record = overflow.example[1]
    assert 'PENALTY= 600.00' in expected[record - 1]
    assert 'PENALTY=1000.00' in overflow.missed  # the full number would have been capped at 750, plus 250


@needs_cobc
def test_quiet_traps_get_a_generated_input(tmp_path):
    source, _, _, _, plan = scanned(settings.samples_dir / 'emi', tmp_path)
    quiet = [p for p in plan.traps if p.kind == 'SIZE OVERFLOW' and p.triggered]
    assert quiet and all(not p.uploaded and p.example[0] == 'generated' for p in quiet)
    assert all(n <= len(plan.records) for p in quiet for n in p.generated)


@needs_cobc
@pytest.mark.parametrize('name', SAMPLES)
def test_reference_ports_pass_the_trap_tests(name, tmp_path):
    plan = scanned(settings.samples_dir / name, tmp_path)[4]
    path = tmp_path / 'generated.txt'
    path.write_text('\n'.join(plan.records) + '\n', newline='\n')
    for target, file in (('python', 'reference.py'), ('java', 'reference.java')):
        if target == 'java' and not (settings.java and settings.javac):
            continue
        run = run_port((settings.samples_dir / name / file).read_text(encoding='utf-8'), path, settings, target)
        assert compare(plan.records, plan.expected, run.lines, run.error).mismatches == [], target


@needs_cobc
def test_free_format_size_error_and_carried_state(tmp_path):
    kinds = {}
    for name in ('goldloan', 'locker', 'sweep'):
        kinds[name] = {p.kind for p in scanned(NEW / name, tmp_path)[4].traps if p.uploaded}
    assert kinds == {
        'goldloan': {'ROUNDED', 'TRUNCATION', 'SIZE ERROR'},
        'locker': {'ROUNDED', 'TRUNCATION', 'SIZE OVERFLOW'},
        'sweep': {'ROUNDED'},
    }


@needs_cobc
def test_traps_reach_the_prompts_and_are_repaired_first(tmp_path):
    folder = settings.samples_dir / 'cheque'
    source, records, expected, path, plan = scanned(folder, tmp_path)
    overflow = next(p for p in plan.traps if p.kind == 'SIZE OVERFLOW' and p.uploaded)
    seen = {}

    class Recorder(FakeModernizer):
        def translate(self, cobol_source, analysis):
            seen['traps'] = analysis.traps
            return super().translate(cobol_source, analysis)

        def repair(self, cobol_source, analysis, previous_code, mismatches):
            seen['failing'] = mismatches
            return Translation((folder / 'reference.py').read_text(encoding='utf-8'))

    result = repair_loop(source, records, path, expected, Recorder(), settings, 3, probes=plan.traps)
    assert any(t.type == 'SIZE OVERFLOW' and t.line == overflow.line for t in seen['traps'])
    assert not any(t.type == 'SIZE OVERFLOW' for t in result.analysis.traps)  # the AI's own list is kept as it was
    assert result.first is not None and not result.first[0].passed and result.comparison.passed
    assert seen['failing']


def test_rarest_trap_comes_first():
    failing = [Mismatch(n, 'F', '', '', '') for n in (1, 2, 3, 4, 5)]
    assert [m.record for m in traps_first(failing, [{1, 2, 3, 5}, {4}])] == [4, 1, 2, 3, 5]
    assert traps_first(failing, []) == failing


def test_ai_traps_are_matched_by_kind_and_line():
    source, _ = load(settings.samples_dir / 'cheque')
    probes = find_probes(source, read_flow(source))
    overflow = next(p for p in probes if p.kind == 'SIZE OVERFLOW')
    overflow.uploaded = {51}
    assert match(Trap(overflow.line, 'HIGH-ORDER TRUNCATION', 'high'), probes) is overflow
    assert match(Trap(overflow.line, 'REDEFINES', 'low'), probes) is None
    assert [t.type for t in with_scanned([], probes)] == ['SIZE OVERFLOW']
    assert with_scanned([Trap(overflow.line, 'OVERFLOW', 'high')], probes) == [Trap(overflow.line, 'OVERFLOW', 'high')]


@needs_cobc
def test_logic_endpoint_reports_traps():
    job = wait_for(upload().json()['job_id'])
    traps = client.get(f'/api/v1/jobs/{job["job_id"]}/logic').json()['traps']
    top = traps[0]
    assert top['type'] == 'ROUNDED' and top['found_by'] == 'both' and top['status'] == 'passed'
    assert top['uploaded_records'] > 0 and top['first_attempt_failed'] > 0 and top['failed_records'] == 0
    assert top['example']['cobol'] != top['example']['missed']
    assert all(t['status'] != 'failed' for t in traps)
    assert len(job['traps']) <= len(traps)


@pytest.mark.parametrize(
    ('code', 'measured', 'expected'),
    [
        ('05 IN-OUTSTAND PIC S9(7)V99 SIGN LEADING SEPARATE.', False, EXPLAIN['SIGNED FIELD']),
        ('05 IN-PAID PIC 9(7)V99.', False, EXPLAIN['SIGN']),
        ('MOVE A TO B', False, UNKNOWN),
        ('COMPUTE WS-NET = A - B', True, EXPLAIN['SIGN']),
    ],
)
def test_a_signed_field_is_never_described_as_unsigned(code, measured, expected):
    assert explain('SIGN', code, measured) == expected
