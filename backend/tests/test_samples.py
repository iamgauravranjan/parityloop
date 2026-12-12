"""Every bundled sample: the hand-written reference port matches GnuCOBOL on every input."""

import pytest

from app.config import settings
from app.parity import compare
from app.pipeline import cobol_outputs
from app.runners.python import run_python
from app.validation import check_records

SAMPLES = sorted(p.name for p in settings.samples_dir.iterdir() if (p / 'reference.py').exists())


def test_every_sample_has_a_reference_and_input():
    names = sorted(p.name for p in settings.samples_dir.iterdir() if (p / 'program.cbl').exists())
    assert len(names) >= 6
    assert names == SAMPLES
    for name in names:
        assert (settings.samples_dir / name / 'input.txt').exists()


@pytest.mark.skipif(not settings.cobc, reason='GnuCOBOL (cobc) is not installed')
@pytest.mark.parametrize('name', SAMPLES)
def test_reference_matches_cobol(name):
    folder = settings.samples_dir / name
    input_path = folder / 'input.txt'
    records = check_records(input_path.read_bytes(), 10_000_000)
    expected = cobol_outputs((folder / 'program.cbl').read_text(encoding='utf-8'), input_path, settings)
    run = run_python((folder / 'reference.py').read_text(encoding='utf-8'), input_path, settings)
    result = compare(records, expected, run.lines, run.error)
    shown = [
        f'record {f.record} {f.field}: COBOL {f.expected!r}, Python {f.got!r}' for f in result.parity.failures[:10]
    ]
    assert result.passed, '\n'.join(shown)
