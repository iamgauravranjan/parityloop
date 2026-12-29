"""Gemini implementation of the Modernizer protocol (google-genai SDK).

Configured from the environment:
  GEMINI_API_KEY   required
  GEMINI_MODEL     optional, default gemini-3.5-flash-lite
  GEMINI_BACKUP_MODEL  optional, default gemini-3.1-flash-lite; empty turns the backup off
"""

from __future__ import annotations

import json
import logging
import os
import re
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any

import httpx
from google import genai
from google.genai import errors, types

from . import prompts
from .interface import AIError, Analysis, InputField, Mismatch, Rule, Translation, Trap, Usage
from .java_layout import readable_java

log = logging.getLogger('parityloop.gemini')

try:  # google-genai 3.x sends requests with httpx2; older versions use httpx
    import httpx2

    NETWORK_ERRORS: tuple[type[BaseException], ...] = (httpx.HTTPError, httpx2.HTTPError, OSError)
except ImportError:  # pragma: no cover
    NETWORK_ERRORS = (httpx.HTTPError, OSError)

DEFAULT_MODEL = 'gemini-3.5-flash-lite'  # its free tier allows more runs a day than gemini-3.8-flash
RETRYABLE_STATUS = {429, 500, 502, 503, 504}
ATTEMPTS = 5  # waits of 2, 4, 8 and 16 seconds: overload (503) often clears within that
DEFAULT_BACKUP = 'gemini-3.1-flash-lite'  # each model has its own free quota
ATTEMPTS_WITH_BACKUP = 2  # with another model ready, do not wait long for a busy one
SWITCH_AFTER = 45.0
GIVE_UP_AFTER = 150.0  # seconds for one call including retries
TIMEOUT_MS = 75_000  # an overloaded Gemini can hang until the request times out


@dataclass(frozen=True)
class Price:
    model: str
    starts: date
    input_per_million: Decimal
    output_per_million: Decimal  # output includes thinking tokens


# Paid-tier list prices from ai.google.dev/pricing, checked 2026-12-13 (Flash-Lite 2026-12-29). The latest entry
# whose start date has passed applies. Unknown models are costed at 0 (logged).
PRICES = [
    Price('gemini-3.8-flash', date(2000, 1, 1), Decimal('0.75'), Decimal('3.75')),
    Price('gemini-3.8-flash', date(2027, 1, 1), Decimal('1.50'), Decimal('7.50')),
    Price('gemini-3.5-flash-lite', date(2000, 1, 1), Decimal('0.30'), Decimal('2.50')),
    Price('gemini-3.1-flash-lite', date(2000, 1, 1), Decimal('0.25'), Decimal('1.50')),
    Price('gemini-4-carbon', date(2000, 1, 1), Decimal('4.00'), Decimal('20.00')),
]


def price_for(model: str, today: date | None = None) -> Price | None:
    today = today or date.today()
    found = [p for p in PRICES if model.startswith(p.model) and p.starts <= today]
    return max(found, key=lambda p: p.starts) if found else None


def cost_of(model: str, input_tokens: int, output_tokens: int, today: date | None = None) -> Decimal:
    price = price_for(model, today)
    if price is None:
        log.warning('No price known for %s; cost counted as 0', model)
        return Decimal(0)
    million = Decimal(1_000_000)
    return (
        Decimal(input_tokens) * price.input_per_million + Decimal(output_tokens) * price.output_per_million
    ) / million


def thinking_for(model: str) -> types.ThinkingConfig | None:
    """Flash-Lite hardly thinks unless asked, and then repeats its mistakes when repairing."""
    level = os.environ.get('GEMINI_THINKING') or ('medium' if 'flash-lite' in model else '')
    return types.ThinkingConfig(thinking_level=level.upper()) if level else None


FENCE = re.compile(r'^\s*```(?:python|py|java)?\s*\n(.*?)\n\s*```\s*$', re.DOTALL)


def clean_code(code: str) -> str:
    match = FENCE.match(code)
    return (match.group(1) if match else code).strip() + '\n'


class GeminiModernizer:
    def __init__(
        self,
        client: Any = None,
        model: str | None = None,
        sleep: Callable[[float], None] = time.sleep,
        backup: str | None = None,
    ) -> None:
        self.model = model or os.environ.get('GEMINI_MODEL') or DEFAULT_MODEL
        self.model_name = self.model
        self.backup = backup if backup != self.model else None
        self.switched: AIError | None = None  # why the backup model took over, once it has
        self._sleep = sleep
        if client is None:
            api_key = os.environ.get('GEMINI_API_KEY')
            if not api_key:
                raise AIError('GEMINI_UNAVAILABLE', 'GEMINI_API_KEY is not set.', retryable=False)
            client = genai.Client(api_key=api_key, http_options=types.HttpOptions(timeout=TIMEOUT_MS))
        self._client = client

    # -- one JSON call, with retries and error mapping ---------------------------------

    def _call(self, system: str, prompt: str, schema: dict) -> tuple[dict, Usage]:
        if not self.backup or self.switched:
            return self._call_model(system, prompt, schema, ATTEMPTS, GIVE_UP_AFTER)
        try:
            return self._call_model(system, prompt, schema, ATTEMPTS_WITH_BACKUP, SWITCH_AFTER)
        except AIError as exc:
            log.warning('%s failed (%s), switching to %s', self.model, exc.message, self.backup)
            first, self.model = self.model, self.backup
            try:
                answer = self._call_model(system, prompt, schema, ATTEMPTS_WITH_BACKUP, SWITCH_AFTER)
            except AIError as second:
                log.warning('The backup model failed too: %s', second.message)
                self.model = first
                raise exc from second
            # The rest of this run stays on the backup, so it does not wait for the first model again.
            self.switched, self.model_name = exc, self.model
            return answer

    def _call_model(
        self, system: str, prompt: str, schema: dict, attempts: int, give_up_after: float
    ) -> tuple[dict, Usage]:
        config = types.GenerateContentConfig(
            system_instruction=system,
            response_mime_type='application/json',
            response_json_schema=schema,
            thinking_config=thinking_for(self.model),
        )
        last_error: AIError | None = None
        first_try = time.monotonic()
        for attempt in range(1, attempts + 1):
            started = time.monotonic()
            try:
                response = self._client.models.generate_content(model=self.model, contents=prompt, config=config)
            except errors.APIError as exc:
                last_error = self._map_api_error(exc)
            except NETWORK_ERRORS as exc:
                last_error = AIError('GEMINI_UNAVAILABLE', f'Could not reach Gemini ({type(exc).__name__}).')
            except Exception as exc:  # noqa: BLE001 - an SDK failure must not crash the job
                log.exception('Unexpected error from the Gemini SDK')
                last_error = AIError('GEMINI_UNAVAILABLE', f'Gemini call failed ({type(exc).__name__}).')
            else:
                usage = self._usage(response, time.monotonic() - started)
                try:
                    data = json.loads(response.text or '')
                except ValueError:
                    last_error = AIError('GEMINI_UNAVAILABLE', 'Gemini returned a reply that is not valid JSON.')
                else:
                    if isinstance(data, dict):
                        return data, usage
                    last_error = AIError('GEMINI_UNAVAILABLE', 'Gemini returned JSON of the wrong shape.')
            out_of_time = time.monotonic() - first_try > give_up_after
            # A used-up quota does not come back in seconds, so go straight to the backup if there is one.
            switch = last_error.code == 'GEMINI_RATE_LIMIT' and attempts < ATTEMPTS
            if not last_error.retryable or switch or attempt == attempts or out_of_time:
                break
            delay = 2.0 * 2 ** (attempt - 1)
            log.warning('Gemini call failed (%s), retrying in %.0fs', last_error.message, delay)
            self._sleep(delay)
        assert last_error is not None
        raise last_error

    @staticmethod
    def _map_api_error(exc: errors.APIError) -> AIError:
        code = getattr(exc, 'code', None)
        detail = getattr(exc, 'message', None) or str(exc)
        if code == 429:
            return _rate_limit_error(str(exc))
        if code in RETRYABLE_STATUS:
            return AIError('GEMINI_UNAVAILABLE', f'Gemini is unavailable right now ({code}). Try again.')
        return AIError('GEMINI_UNAVAILABLE', f'Gemini refused the request ({code}): {detail}', retryable=False)

    def _usage(self, response: Any, seconds: float) -> Usage:
        meta = getattr(response, 'usage_metadata', None)
        prompt_tokens = (getattr(meta, 'prompt_token_count', None) or 0) if meta else 0
        output_tokens = 0
        if meta:
            output_tokens = (getattr(meta, 'candidates_token_count', None) or 0) + (
                getattr(meta, 'thoughts_token_count', None) or 0
            )
        total = (getattr(meta, 'total_token_count', None) or 0) if meta else 0
        return Usage(
            tokens=max(total, prompt_tokens + output_tokens),
            seconds=round(seconds, 2),
            cost_usd=cost_of(self.model, prompt_tokens, output_tokens),
        )

    # -- the Modernizer protocol -----------------------------------------------------

    def analyze(self, cobol_source: str) -> Analysis:
        data, usage = self._call(prompts.SYSTEM_ANALYST, prompts.analyze_prompt(cobol_source), prompts.ANALYSIS_SCHEMA)
        line_count = cobol_source.count('\n') + 1
        return Analysis(
            rules=_rules(data.get('rules'), line_count),
            traps=_traps(data.get('traps'), line_count),
            input_layout=_layout(data.get('input_layout')),
            usage=usage,
        )

    def translate(self, cobol_source: str, analysis: Analysis) -> Translation:
        return self._code(prompts.system_porter(), prompts.translate_prompt(cobol_source, analysis))

    def repair(
        self, cobol_source: str, analysis: Analysis, previous_code: str, mismatches: list[Mismatch]
    ) -> Translation:
        prompt = prompts.repair_prompt(cobol_source, analysis, previous_code, mismatches)
        return self._code(prompts.system_porter(), prompt)

    def translate_java(self, cobol_source: str, analysis: Analysis) -> Translation:
        data, usage = self._call(
            prompts.JAVA_SYSTEM_PORTER, prompts.translate_java_prompt(cobol_source, analysis), prompts.JAVA_CODE_SCHEMA
        )
        code = data.get('java_code')
        if not isinstance(code, str) or not code.strip():
            raise AIError('GEMINI_UNAVAILABLE', 'Gemini returned no Java code.')
        return Translation('', usage, readable_java(clean_code(code)))

    def repair_java(
        self,
        cobol_source: str,
        analysis: Analysis,
        previous_code: str,
        mismatches: list[Mismatch],
        compile_error: str | None = None,
    ) -> Translation:
        prompt = prompts.repair_java_prompt(cobol_source, analysis, previous_code, mismatches, compile_error)
        data, usage = self._call(prompts.JAVA_SYSTEM_PORTER, prompt, prompts.JAVA_CODE_SCHEMA)
        code = data.get('java_code')
        if not isinstance(code, str) or not code.strip():
            raise AIError('GEMINI_UNAVAILABLE', 'Gemini returned no Java code.')
        return Translation('', usage, readable_java(clean_code(code)))

    def one_shot(self, cobol_source: str) -> Translation:
        return self._code(prompts.SYSTEM_BASELINE, prompts.one_shot_prompt(cobol_source))

    def _code(self, system: str, prompt: str) -> Translation:
        data, usage = self._call(system, prompt, prompts.CODE_SCHEMA)
        code = data.get('python_code')
        if not isinstance(code, str) or not code.strip():
            raise AIError('GEMINI_UNAVAILABLE', 'Gemini returned no Python code.')
        return Translation(clean_code(code), usage)


# -- turning loosely typed JSON into the interface dataclasses -----------------------


def _items(value: Any) -> list[dict]:
    return [v for v in value if isinstance(v, dict)] if isinstance(value, list) else []


def _line(value: Any, line_count: int) -> int | None:
    return value if isinstance(value, int) and 1 <= value <= line_count else None


def _rules(value: Any, line_count: int) -> list[Rule]:
    rules = []
    for n, item in enumerate(_items(value), start=1):
        text = str(item.get('text') or '').strip()
        if not text:
            continue
        lines = [ln for ln in (_line(v, line_count) for v in item.get('cobol_lines') or []) if ln is not None]
        reason = str(item.get('reason') or '').strip() or None
        needs_review = bool(item.get('needs_review'))
        rules.append(Rule(f'r{n}', text, sorted(set(lines)), needs_review, reason if needs_review else None))
    return rules


def _traps(value: Any, line_count: int) -> list[Trap]:
    traps = []
    for item in _items(value):
        line = _line(item.get('line'), line_count)
        severity = item.get('severity') if item.get('severity') in ('low', 'medium', 'high') else 'medium'
        kind = str(item.get('type') or '').strip().upper()
        if line is not None and kind:
            traps.append(Trap(line, kind, severity))
    return traps


def _layout(value: Any) -> list[InputField]:
    fields = []
    for item in _items(value):
        start, length = item.get('start'), item.get('length')
        if isinstance(start, int) and isinstance(length, int) and start >= 0 and length > 0:
            fields.append(InputField(str(item.get('name') or '?'), start, length, str(item.get('pic') or '')))
    return fields


def _rate_limit_error(detail: str) -> AIError:
    """Tell a per-minute limit (worth retrying) from a used-up daily quota (not worth it)."""
    if 'PerDay' not in detail:
        return AIError('GEMINI_RATE_LIMIT', 'Gemini rate limit reached. Wait a minute and try again.')
    limit = re.search(r"quotaValue['\"]?:\s*['\"]?(\d+)", detail)
    delay = re.search(r"retryDelay['\"]?:\s*['\"]?(\d+)s", detail)
    per_day = f' ({limit.group(1)} requests a day)' if limit else ''
    when = ''
    if delay:
        hours = int(delay.group(1)) / 3600
        when = f' It resets in about {round(hours)} hours.' if hours >= 1.5 else ' It resets within the hour.'
    return AIError(
        'GEMINI_RATE_LIMIT',
        f"Gemini's daily free quota{per_day} is used up.{when} Enable billing on the API key to keep going now.",
        retryable=False,
    )
