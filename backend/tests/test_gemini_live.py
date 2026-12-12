"""Calls the real Gemini API. Skipped unless RUN_GEMINI_LIVE=1 and GEMINI_API_KEY are set.

set RUN_GEMINI_LIVE=1
.venv\\Scripts\\python -m pytest -q tests/test_gemini_live.py
"""

import os

import pytest

from app.config import settings

pytestmark = pytest.mark.skipif(
    os.environ.get('RUN_GEMINI_LIVE') != '1' or not os.environ.get('GEMINI_API_KEY'),
    reason='set RUN_GEMINI_LIVE=1 and GEMINI_API_KEY to call Gemini',
)


@pytest.mark.skipif(not settings.cobc, reason='GnuCOBOL (cobc) is not installed')
def test_gemini_ports_the_interest_sample():
    from app.ai.gemini import GeminiModernizer
    from app.pipeline import cobol_outputs, repair_loop
    from app.validation import check_records

    folder = settings.samples_dir / 'interest'
    source = (folder / 'program.cbl').read_text(encoding='utf-8')
    input_path = folder / 'input.txt'
    records = check_records(input_path.read_bytes(), 10_000_000)
    expected = cobol_outputs(source, input_path, settings)

    result = repair_loop(source, records, input_path, expected, GeminiModernizer(), settings, settings.max_attempts)

    assert result.analysis.rules, 'Gemini found no business rules'
    assert result.tokens > 0 and result.cost_usd > 0
    assert result.comparison.passed, f'{result.comparison.parity.matched}/{len(records)} matched'
