"""Ports one unseen test program with the real Gemini and records every reply.

Run from backend/ (uses Gemini quota, 2 to 4 calls a program):
  python tests/programs/record_gemini.py goldloan
Replies are kept in .work while a run is unfinished, so running it again after an overload
or a used-up quota continues without repeating calls.
The finished replies go to <program>/gemini.json, replayed by tests/test_new_programs.py.
"""

import json
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

BACKEND = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(BACKEND))

from app.ai.gemini import GeminiModernizer  # noqa: E402
from app.ai.interface import AIError  # noqa: E402
from app.config import settings  # noqa: E402
from app.pipeline import cobol_outputs, repair_loop  # noqa: E402
from app.validation import check_cobol, check_records  # noqa: E402


class Recorder:
    def __init__(self, client, partial: Path):
        self.client, self.models, self.partial = client, self, partial
        self.replies = json.loads(partial.read_text(encoding='utf-8')) if partial.exists() else []
        self.saved = list(self.replies)

    def generate_content(self, **kwargs):
        if self.saved:
            return self.as_response(self.saved.pop(0))
        response = self.client.models.generate_content(**kwargs)
        meta = response.usage_metadata
        self.replies.append(
            {
                'text': response.text,
                'prompt_tokens': meta.prompt_token_count or 0,
                'output_tokens': meta.candidates_token_count or 0,
                'thought_tokens': meta.thoughts_token_count or 0,
            }
        )
        self.partial.write_text(json.dumps(self.replies), encoding='utf-8')
        return response

    @staticmethod
    def as_response(r):
        meta = SimpleNamespace(
            prompt_token_count=r['prompt_tokens'],
            candidates_token_count=r['output_tokens'],
            thoughts_token_count=r['thought_tokens'],
            total_token_count=r['prompt_tokens'] + r['output_tokens'] + r['thought_tokens'],
        )
        return SimpleNamespace(text=r['text'], usage_metadata=meta)


def record(name: str) -> int:
    folder = Path(__file__).parent / name
    source = check_cobol('program.cbl', (folder / 'program.cbl').read_bytes(), settings.max_upload_bytes)
    records = check_records((folder / 'input.txt').read_bytes(), settings.max_upload_bytes)
    modernizer = GeminiModernizer()
    recorder = Recorder(modernizer._client, settings.work_dir / f'gemini-{name}-partial.json')
    modernizer._client = recorder
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / 'input.txt'
        path.write_text('\n'.join(records) + '\n', encoding='utf-8', newline='\n')
        expected = cobol_outputs(source, path, settings)
        try:
            result = repair_loop(source, records, path, expected, modernizer, settings, settings.max_attempts)
        except AIError as exc:
            print(f'{name}: stopped after {len(recorder.replies)} replies: {exc.message}')
            return 3
    data = {'model': modernizer.model, 'replies': recorder.replies}
    (folder / 'gemini.json').write_text(json.dumps(data, indent=2) + '\n', encoding='utf-8', newline='\n')
    recorder.partial.unlink(missing_ok=True)
    parity = result.comparison.parity
    print(f'{name}: {parity.matched}/{parity.records} in {len(result.attempts)} attempt(s), ${result.cost_usd:.4f}')
    for f in parity.failures[:5]:
        print('  ', f)
    return 0


if __name__ == '__main__':
    sys.exit(record(sys.argv[1]))
