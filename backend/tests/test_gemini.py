"""GeminiModernizer with a scripted client: no network, no API key."""

import json
from datetime import date
from decimal import Decimal
from types import SimpleNamespace

import pytest
from google.genai import errors

from app.ai import get_modernizer, prompts
from app.ai.gemini import ATTEMPTS, GeminiModernizer, clean_code, cost_of, thinking_for
from app.ai.interface import AIError, Analysis, Translation, Usage
from app.config import settings
from app.pipeline import cobol_outputs, repair_loop
from app.runners import port
from app.validation import check_records

SAMPLE = settings.samples_dir / 'tds'


def reply(data, prompt_tokens=1000, output_tokens=400, thoughts=100):
    meta = SimpleNamespace(
        prompt_token_count=prompt_tokens,
        candidates_token_count=output_tokens,
        thoughts_token_count=thoughts,
        total_token_count=prompt_tokens + output_tokens + thoughts,
    )
    text = data if isinstance(data, str) else json.dumps(data)
    return SimpleNamespace(text=text, usage_metadata=meta)


class ScriptedClient:
    def __init__(self, *replies):
        self.replies = list(replies)
        self.calls = []
        self.models = self

    def generate_content(self, *, model, contents, config):
        self.calls.append(SimpleNamespace(model=model, contents=contents, config=config))
        item = self.replies.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


def modernizer(*replies, model='gemini-3.8-flash'):
    client = ScriptedClient(*replies)
    return GeminiModernizer(client=client, model=model, sleep=lambda _s: None), client


@pytest.mark.skipif(
    not settings.cobc or not (settings.java and settings.javac), reason='GnuCOBOL and Java are required'
)
def test_java_scripted_gemini_translate_fail_repair_pass(monkeypatch):
    folder = settings.samples_dir / 'emi'
    source = (folder / 'program.cbl').read_text(encoding='utf-8')
    input_path = folder / 'input.txt'
    records = input_path.read_text(encoding='utf-8').splitlines()
    expected = cobol_outputs(source, input_path, settings)
    wrong = (folder / 'reference.java').read_text(encoding='utf-8').replace('2, true, 7, false', '2, false, 7, false')
    good = (folder / 'reference.java').read_text(encoding='utf-8')
    m, client = modernizer(
        reply({'rules': [], 'traps': [], 'input_layout': []}), reply({'java_code': wrong}), reply({'java_code': good})
    )

    def forbidden_python(*args, **kwargs):
        raise AssertionError('Java repair loop called run_python')

    monkeypatch.setattr(port, 'run_python', forbidden_python)
    result = repair_loop(source, records, input_path, expected, m, settings, 3, target='java')
    assert result.comparison.passed
    assert len(result.attempts) >= 2
    assert any('java' in str(call.contents).lower() or 'Ported' in str(call.contents) for call in client.calls)


@pytest.mark.skipif(not (settings.java and settings.javac), reason='Java is required')
def test_java_compile_error_is_given_to_repair(monkeypatch):

    folder = settings.samples_dir / 'emi'
    source = (folder / 'program.cbl').read_text(encoding='utf-8')
    good = (folder / 'reference.java').read_text(encoding='utf-8')

    class CompileRepairModernizer:
        model_name = 'fake'

        def __init__(self):
            self.compile_error = None

        def analyze(self, cobol_source):
            return Analysis([], [], usage=Usage())

        def translate_java(self, cobol_source, analysis):
            return Translation('', Usage(), 'public class Ported { nope }')

        def repair_java(self, cobol_source, analysis, previous_code, mismatches, compile_error=None):
            self.compile_error = compile_error
            return Translation('', Usage(), good)

        def translate(self, cobol_source, analysis):
            raise AssertionError('Python translate called')

        def repair(self, cobol_source, analysis, previous_code, mismatches):
            raise AssertionError('Python repair called')

    m = CompileRepairModernizer()
    input_path = folder / 'input.txt'
    records = input_path.read_text(encoding='utf-8').splitlines()
    expected = cobol_outputs(source, input_path, settings)
    result = repair_loop(source, records, input_path, expected, m, settings, 3, target='java')
    assert result.comparison.passed
    assert m.compile_error and 'Java compile error' in m.compile_error


ANALYSIS = {
    'rules': [
        {
            'id': 'x',
            'text': 'Monthly interest is balance times rate over 12, rounded.',
            'cobol_lines': [31, 999],
            'needs_review': True,
            'reason': 'ROUNDED is half away from zero',
        },
        {'id': 'y', 'text': 'Account id is copied.', 'cobol_lines': [33], 'needs_review': False, 'reason': 'ignored'},
        {'id': 'z', 'text': '   ', 'cobol_lines': [], 'needs_review': False, 'reason': ''},
    ],
    'traps': [
        {'line': 31, 'type': 'rounded', 'severity': 'high'},
        {'line': 0, 'type': 'X', 'severity': 'low'},
        {'line': 18, 'type': 'SIGN', 'severity': 'weird'},
    ],
    'input_layout': [
        {'name': 'IN-ACCOUNT', 'start': 0, 'length': 7, 'pic': 'X(7)'},
        {'name': 'BAD', 'start': -1, 'length': 3, 'pic': '9'},
    ],
}


def test_analyze_requests_json_and_cleans_the_reply():
    m, client = modernizer(reply(ANALYSIS))
    source = (SAMPLE / 'program.cbl').read_text(encoding='utf-8')
    analysis = m.analyze(source)

    call = client.calls[0]
    assert call.model == 'gemini-3.8-flash'
    assert call.config.response_mime_type == 'application/json'
    assert call.config.response_json_schema['required'] == ['rules', 'traps', 'input_layout']
    assert '  31|' in call.contents  # numbered source, so line numbers can be cited

    assert [r.id for r in analysis.rules] == ['r1', 'r2']
    assert analysis.rules[0].cobol_lines == [31]  # 999 is past the end of the file
    assert analysis.rules[1].reason is None  # no reason unless it needs review
    assert [(t.line, t.type, t.severity) for t in analysis.traps] == [(31, 'ROUNDED', 'high'), (18, 'SIGN', 'medium')]
    assert [f.name for f in analysis.input_layout] == ['IN-ACCOUNT']
    assert analysis.usage.tokens == 1500
    assert analysis.usage.cost_usd == cost_of('gemini-3.8-flash', 1000, 500)


def test_cost_uses_the_dated_price_table():
    assert cost_of('gemini-3.8-flash', 1_000_000, 1_000_000, date(2026, 12, 13)) == Decimal('4.50')
    assert cost_of('gemini-3.8-flash', 1_000_000, 1_000_000, date(2027, 1, 1)) == Decimal('9.00')
    assert cost_of('gemini-4-carbon', 1_000_000, 0, date(2026, 12, 13)) == Decimal('4.00')
    assert cost_of('some-future-model', 1_000_000, 1_000_000) == Decimal(0)


def test_translate_strips_fences_and_sends_the_runtime_api():
    m, client = modernizer(reply({'python_code': '```python\ndef run(records):\n    return []\n```'}))
    result = m.translate('       PROGRAM-ID. X.', Analysis(rules=[], traps=[]))
    assert result.python_code == 'def run(records):\n    return []\n'
    system = client.calls[0].config.system_instruction
    assert 'format_edited(value, pic)' in system and 'column 73' in system


def test_one_shot_gets_no_runtime_help():
    m, client = modernizer(reply({'python_code': 'def run(records):\n    return records\n'}))
    m.one_shot('       PROGRAM-ID. X.')
    assert 'cobol_decimal.format_edited' not in client.calls[0].config.system_instruction


def test_rate_limit_is_retried_then_reported():
    limit = errors.ClientError(429, {'error': {'code': 429, 'message': 'quota', 'status': 'RESOURCE_EXHAUSTED'}})
    m, client = modernizer(*[limit] * ATTEMPTS)
    with pytest.raises(AIError) as caught:
        m.one_shot('X')
    assert caught.value.code == 'GEMINI_RATE_LIMIT' and caught.value.retryable
    assert len(client.calls) == ATTEMPTS


def test_used_up_daily_quota_is_not_retried():
    body = {
        'error': {
            'code': 429,
            'message': 'quota exceeded',
            'status': 'RESOURCE_EXHAUSTED',
            'details': [
                {'violations': [{'quotaId': 'GenerateRequestsPerDayPerProjectPerModel-FreeTier', 'quotaValue': '20'}]},
                {'retryDelay': '51442s'},
            ],
        }
    }
    m, client = modernizer(errors.ClientError(429, body))
    with pytest.raises(AIError) as caught:
        m.one_shot('X')
    assert caught.value.code == 'GEMINI_RATE_LIMIT' and not caught.value.retryable
    assert '20 requests a day' in caught.value.message and 'about 14 hours' in caught.value.message
    assert len(client.calls) == 1


def test_server_error_recovers_on_retry():
    busy = errors.ServerError(503, {'error': {'code': 503, 'message': 'overloaded', 'status': 'UNAVAILABLE'}})
    m, client = modernizer(busy, reply({'python_code': 'def run(records):\n    return []\n'}))
    assert m.one_shot('X').python_code.startswith('def run')
    assert len(client.calls) == 2


def test_bad_request_is_not_retried():
    bad = errors.ClientError(400, {'error': {'code': 400, 'message': 'bad schema', 'status': 'INVALID_ARGUMENT'}})
    m, client = modernizer(bad)
    with pytest.raises(AIError) as caught:
        m.one_shot('X')
    assert caught.value.code == 'GEMINI_UNAVAILABLE' and not caught.value.retryable
    assert len(client.calls) == 1


def test_invalid_json_and_empty_code_are_errors():
    m, _ = modernizer(reply('not json'), reply('not json'), reply('still not'))
    with pytest.raises(AIError):
        m.one_shot('X')
    m, _ = modernizer(reply({'python_code': '  '}))
    with pytest.raises(AIError):
        m.one_shot('X')


def test_clean_code_leaves_plain_code_alone():
    assert clean_code('x = 1') == 'x = 1\n'


@pytest.mark.skipif(not settings.cobc, reason='GnuCOBOL (cobc) is not installed')
def test_repair_loop_with_gemini_replies():
    reference = (SAMPLE / 'reference.py').read_text(encoding='utf-8')
    wrong = reference.replace('rounded=True', 'rounded=False')
    m, client = modernizer(reply(ANALYSIS), reply({'python_code': wrong}), reply({'python_code': reference}))
    source = (SAMPLE / 'program.cbl').read_text(encoding='utf-8')
    input_path = SAMPLE / 'input.txt'
    records = check_records(input_path.read_bytes(), 10_000_000)
    expected = cobol_outputs(source, input_path, settings)

    result = repair_loop(source, records, input_path, expected, m, settings, 3)

    assert [a.status for a in result.attempts] == ['failed', 'passed']
    assert result.comparison.parity.matched == len(records)
    repair_request = client.calls[2].contents
    assert 'simplest inputs we found that still fail' in repair_request
    assert 'Python printed' in repair_request and 'rounded=False' in repair_request


def test_network_drop_is_retried():
    import httpx2

    drop = httpx2.RemoteProtocolError('Server disconnected without sending a response.')
    m, client = modernizer(drop, reply({'python_code': 'def run(records):\n    return []\n'}))
    assert m.one_shot('X').python_code.startswith('def run')
    assert len(client.calls) == 2


def test_unexpected_sdk_error_becomes_unavailable():
    m, _ = modernizer(ValueError('odd'), ValueError('odd'), ValueError('odd'))
    with pytest.raises(AIError) as caught:
        m.one_shot('X')
    assert caught.value.code == 'GEMINI_UNAVAILABLE'


def test_flash_lite_is_asked_to_think(monkeypatch):
    monkeypatch.delenv('GEMINI_THINKING', raising=False)
    assert thinking_for('gemini-3.8-flash') is None
    assert thinking_for('gemini-3.5-flash-lite').thinking_level.value == 'MEDIUM'
    monkeypatch.setenv('GEMINI_THINKING', 'high')
    assert thinking_for('gemini-3.5-flash-lite').thinking_level.value == 'HIGH'


def test_flash_lite_has_a_price():
    assert cost_of('gemini-3.5-flash-lite', 1_000_000, 1_000_000) == Decimal('2.80')


def test_java_instructions_use_the_java_helper_names():
    assert 'cobol_decimal' not in prompts.JAVA_SYSTEM_PORTER
    assert 'CobolDecimal.compute(value, 2, true, 4, false)' in prompts.JAVA_SYSTEM_PORTER


CODE = {'python_code': 'def run(records):\n    return []\n'}
QUOTA = errors.ClientError(429, {'error': {'code': 429, 'message': 'quota', 'status': 'RESOURCE_EXHAUSTED'}})
BUSY = errors.ServerError(503, {'error': {'code': 503, 'message': 'overloaded', 'status': 'UNAVAILABLE'}})


@pytest.mark.parametrize(('failures', 'tries'), [([QUOTA], 1), ([BUSY, BUSY], 2)])
def test_backup_model_takes_over_and_stays(failures, tries):
    client = ScriptedClient(*failures, reply(CODE), reply(CODE))
    m = GeminiModernizer(client=client, model='main', sleep=lambda _s: None, backup='spare')
    m.one_shot('X')
    m.one_shot('X')
    assert [c.model for c in client.calls] == ['main'] * tries + ['spare', 'spare']
    assert m.model_name == 'spare' and m.switched is not None


def test_when_both_models_fail_the_first_reason_is_reported():
    client = ScriptedClient(QUOTA, BUSY, BUSY)
    m = GeminiModernizer(client=client, model='main', sleep=lambda _s: None, backup='spare')
    with pytest.raises(AIError) as caught:
        m.one_shot('X')
    assert caught.value.code == 'GEMINI_RATE_LIMIT'
    assert m.model_name == 'main' and m.switched is None


def test_only_runs_get_a_backup_model(monkeypatch):
    monkeypatch.setenv('PARITYLOOP_AI', 'auto')
    monkeypatch.setenv('GEMINI_API_KEY', 'not-a-real-key')
    monkeypatch.setenv('GEMINI_MODEL', 'main')
    monkeypatch.delenv('GEMINI_BACKUP_MODEL', raising=False)
    assert get_modernizer(with_backup=True).backup == 'gemini-3.1-flash-lite'
    assert get_modernizer().backup is None  # the evaluation measures one model
    monkeypatch.setenv('GEMINI_BACKUP_MODEL', '')
    assert get_modernizer(with_backup=True).backup is None
