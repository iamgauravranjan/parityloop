"""Baseline (one-shot) versus ParityLoop (analyze + repair loop) over backend/samples.

Run it with:  python -m app.evaluation [--publish]   (from backend/)
The result is saved to .work/evaluation.json and served by GET /api/v1/evaluations/latest.
--publish also writes results/evaluation.json (committed), which is served when .work has
none, for example in a fresh container. Results from the offline fake are never published.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path

from .ai import get_modernizer
from .ai.interface import AIError, Modernizer
from .config import BACKEND_DIR, Settings, settings
from .models import EvalRow, Evaluation
from .parity import compare
from .pipeline import cobol_outputs, money, repair_loop
from .runners.python import run_python
from .validation import check_records


@dataclass
class Totals:
    records: int = 0
    matched: int = 0
    seconds: float = 0.0
    tokens: int = 0
    cost: Decimal = field(default_factory=lambda: Decimal(0))

    def row(self, name: str) -> EvalRow:
        percent = Decimal(self.matched * 100) / Decimal(self.records) if self.records else Decimal(0)
        return EvalRow(
            name=name,
            parity_percent=str(percent.quantize(Decimal('0.1'))),
            failing_cases=self.records - self.matched,
            seconds=round(self.seconds, 1),
            tokens=self.tokens,
            cost_usd=money(self.cost),
        )


def result_path(cfg: Settings) -> Path:
    return cfg.work_dir / 'evaluation.json'


PUBLISHED = BACKEND_DIR / 'results' / 'evaluation.json'


def load_latest(cfg: Settings = settings, published: Path = PUBLISHED) -> Evaluation:
    for path in (result_path(cfg), published):
        if path.exists():
            return Evaluation.model_validate_json(path.read_text(encoding='utf-8'))
    return Evaluation(runs=[])


RATE_LIMIT_WAIT = 65.0  # seconds; free-tier quotas are per minute
RATE_LIMIT_TRIES = 4


def _sample(sample: Path, modernizer: Modernizer, cfg: Settings) -> tuple[Totals, Totals, str]:
    """Baseline and full loop for one sample folder."""
    source = (sample / 'program.cbl').read_text(encoding='utf-8')
    input_path = sample / 'input.txt'
    records = check_records(input_path.read_bytes(), 10_000_000)
    expected = cobol_outputs(source, input_path, cfg)

    started = time.monotonic()
    one = modernizer.one_shot(source)
    run = run_python(one.python_code, input_path, cfg)
    result = compare(records, expected, run.lines, run.error)
    baseline = Totals(
        len(records), result.parity.matched, time.monotonic() - started, one.usage.tokens, one.usage.cost_usd
    )

    full = repair_loop(source, records, input_path, expected, modernizer, cfg, cfg.max_attempts)
    loop = Totals(len(records), full.comparison.parity.matched, full.seconds, full.tokens, full.cost_usd)
    line = (
        f'{sample.name}: one-shot {result.parity.matched}/{len(records)}, '
        f'ParityLoop {full.comparison.parity.matched}/{len(records)} in {len(full.attempts)} attempts'
    )
    return baseline, loop, line


def _add(total: Totals, part: Totals) -> None:
    total.records += part.records
    total.matched += part.matched
    total.seconds += part.seconds
    total.tokens += part.tokens
    total.cost += part.cost


def evaluate(
    modernizer: Modernizer | None = None,
    cfg: Settings = settings,
    sleep: Callable[[float], None] = time.sleep,
) -> Evaluation:
    modernizer = modernizer or get_modernizer()
    baseline, loop = Totals(), Totals()
    for sample in sorted(p for p in cfg.samples_dir.iterdir() if (p / 'program.cbl').exists()):
        for attempt in range(1, RATE_LIMIT_TRIES + 1):
            try:
                one, full, line = _sample(sample, modernizer, cfg)
                break
            except AIError as exc:
                if exc.code != 'GEMINI_RATE_LIMIT' or not exc.retryable or attempt == RATE_LIMIT_TRIES:
                    raise
                print(f'{sample.name}: rate limited, waiting {RATE_LIMIT_WAIT:.0f}s ({attempt}/{RATE_LIMIT_TRIES})')
                sleep(RATE_LIMIT_WAIT)
        _add(baseline, one)
        _add(loop, full)
        print(line, flush=True)

    evaluation = Evaluation(runs=[baseline.row(f'One-shot baseline ({modernizer.model_name})'), loop.row('ParityLoop')])
    result_path(cfg).write_text(evaluation.model_dump_json(indent=2), encoding='utf-8')
    return evaluation


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('--publish', action='store_true', help='also write results/evaluation.json')
    args = parser.parse_args(argv)
    modernizer = get_modernizer()
    if args.publish and 'fake' in modernizer.model_name:
        print('Refusing to publish results from the offline fake. Set GEMINI_API_KEY.', file=sys.stderr)
        return 2
    evaluation = evaluate(modernizer)
    print(json.dumps(evaluation.model_dump(), indent=2))
    if args.publish:
        PUBLISHED.parent.mkdir(exist_ok=True)
        PUBLISHED.write_text(evaluation.model_dump_json(indent=2), encoding='utf-8')
        print(f'Published to {PUBLISHED}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
