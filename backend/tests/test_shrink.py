import pytest

from app.ai.fake import FakeModernizer
from app.config import settings
from app.parity import compare
from app.pipeline import cobol_outputs
from app.runners.python import run_python
from app.shrink import _key, shrink_failures, simpler_values

SAMPLE = settings.samples_dir / 'tds'


def test_simpler_values_are_simpler_and_ordered():
    values = simpler_values('0507')
    assert values[0] == '0000'
    assert '0001' in values and '0500' in values and '0007' in values
    assert all(_key(v) < _key('0507') for v in values)
    assert [_key(v) for v in values] == sorted(_key(v) for v in values)
    assert simpler_values('0000') == []


@pytest.mark.skipif(not settings.cobc, reason='GnuCOBOL (cobc) is not installed')
def test_shrunk_records_still_fail_and_are_simpler():
    source = (SAMPLE / 'program.cbl').read_text(encoding='utf-8')
    input_path = SAMPLE / 'input.txt'
    records = input_path.read_text(encoding='utf-8').split('\n')[:-1]
    expected = cobol_outputs(source, input_path, settings)
    layout_and_code = FakeModernizer()
    wrong = layout_and_code.translate(source, layout_and_code.analyze(source)).python_code
    assert 'rounded=False' in wrong
    run = run_python(wrong, input_path, settings)
    result = compare(records, expected, run.lines, run.error)
    assert not result.passed

    layout = FakeModernizer().analyze(source).input_layout
    assert [f.name for f in layout] == ['IN-ACCOUNT', 'IN-DEPOSIT', 'IN-RATE', 'IN-SENIOR', 'IN-PAN']
    shrunk = shrink_failures(source, wrong, layout, result.mismatches, settings)
    assert shrunk, 'expected at least one record to shrink'
    for item in shrunk:
        original = records[item.record - 1]
        assert item.input_record != original
        assert item.input_record[:7] == original[:7]  # the account id is text, left alone
        assert item.input_record[21:] == original[21:]  # so are the Y/N flags
        assert _key(item.input_record[7:21]) < _key(original[7:21])  # deposit and rate got simpler
        assert item.mismatches and all(m.input_record == item.input_record for m in item.mismatches)
