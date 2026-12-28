"""The Outputs panel data: both programs' lines per record, in step with parity."""

import json

import pytest

from app.config import BACKEND_DIR, settings
from app.models import RunOutputs
from app.outputs import build_outputs
from app.parity import compare

from .test_api import assert_error, client, needs_cobc, upload, wait_for


def test_rows_agree_with_parity():
    records = ['r1', 'r2', 'r3']
    cobol = ['A=X;B=0004.17', 'A=Y;B=1.00', 'A=Z;B=2.00']
    python = ['A=X;B=4.17', 'A=Y;B=1.01']  # record 3 has no line
    out = build_outputs(records, cobol, python, None)
    assert [r.match for r in out.rows] == [True, False, False]
    assert [r.diff_fields for r in out.rows] == [[], ['B'], ['A', 'B']]
    assert out.rows[2].python is None and out.rows[2].cobol == 'A=Z;B=2.00'
    assert out.matched == compare(records, cobol, python).parity.matched == 1


def test_crashed_python_has_no_lines():
    out = build_outputs(['r1'], ['A=1'], [], 'ZeroDivisionError: x')
    assert out.python_error == 'ZeroDivisionError: x'
    assert out.rows[0].python is None and not out.rows[0].match


def test_every_mismatch_is_kept_beyond_the_parity_report_cap():
    n = 120  # parity.failures stops at 50
    out = build_outputs(['r'] * n, ['A=1'] * n, ['A=2'] * n, None)
    assert sum(not r.match for r in out.rows) == n


def test_contract_fixture_is_valid():
    path = BACKEND_DIR.parent / 'contract' / 'fixtures' / 'outputs.json'
    RunOutputs.model_validate(json.loads(path.read_text(encoding='utf-8')))


@needs_cobc
def test_outputs_endpoint_returns_every_record():
    job = wait_for(upload().json()['job_id'])
    body = client.get(f'/api/v1/jobs/{job["job_id"]}/outputs').json()
    records = (settings.samples_dir / 'tds' / 'input.txt').read_text(encoding='utf-8').splitlines()
    assert [r['input'] for r in body['rows']] == records
    assert body['matched'] == job['parity']['matched'] == len(records)
    assert all(r['cobol'] and r['python'] and r['match'] for r in body['rows'])
    assert body['python_error'] is None  # nullable keys are present, as the contract requires


@pytest.mark.parametrize('job_id', ['j_nope', '..%2F..'])
def test_outputs_of_an_unknown_job(job_id):
    assert_error(client.get(f'/api/v1/jobs/{job_id}/outputs'), 404, 'NOT_FOUND')
