> **Done, do not run.** Everything this prompt asked for (Gemini modernizer, prompts, `cobol_decimal`,
> samples, Dockerfile, deploy guide) was built on `ankit/backend-core` on 2026-12-13. Kept for the record.

# Prompt for P2's AI assistant: ParityLoop backend, Gemini half

Copy everything below the line into your AI coding assistant, run from your clone of the repo.

---

You are working in the ParityLoop repo (GitHub: iamgauravranjan/parityloop). I am P2 (GitHub iamgauravranjan). My partner Ankit builds the other half of the backend at the same time, so stay strictly inside the files listed as MINE below.

## Project
ParityLoop converts legacy COBOL (bank interest/fee logic) to Python, runs both on the same input records, compares outputs as exact decimals, repairs the Python with Gemini until outputs match, and a human reviews (accept / edit / reject). Hackathon: CODERED'26, Niveus Track 1, PS-1 "Verified AI Modernization of Legacy Code". Gemini must be used inside the product.

The frontend (Vite + React) is done. The REST API contract is `contract/openapi.yaml`; do not change it without telling Ankit.

## Setup
1. `git fetch origin` then `git checkout -b p2/gemini origin/ankit/backend-core`
2. Python 3.11+. Create a venv in `backend/.venv`, then `pip install -r backend/requirements.txt`.
3. `copy backend\.env.example backend\.env` and put your Gemini API key in `GEMINI_API_KEY`. Never commit `backend/.env` or any key.

## The shared contract (read first, do not edit)
`backend/app/ai/interface.py` defines `Modernizer`, the dataclasses (`Analysis`, `Rule`, `Trap`, `InputField`, `Translation`, `Mismatch`, `Usage`), `AIError`, and the program I/O convention. Read its docstring carefully. The pipeline calls:
- `analyze(cobol_source) -> Analysis`
- `translate(cobol_source, analysis) -> Translation` (attempt 1)
- `repair(cobol_source, analysis, previous_code, mismatches) -> Translation` (attempts 2..N)
- `one_shot(cobol_source) -> Translation` (baseline for the evaluation: no analysis, no repair)

`backend/app/ai/__init__.py` imports `GeminiModernizer` from `backend/app/ai/gemini.py` when `GEMINI_API_KEY` is set. If the import fails it falls back to an offline fake.

## MINE: what you build
1. **`backend/app/ai/gemini.py`**: `class GeminiModernizer` implementing `Modernizer` with the `google-genai` SDK.
   - `model_name` from env `GEMINI_MODEL`, with a sensible current default Gemini model.
   - Ask Gemini for structured JSON output (response schema) for `analyze`. Rule ids `r1, r2, ...`. `cobol_lines` are 1-based lines of the uploaded source. Set `needs_review=True` with a `reason` whenever behaviour is uncertain. Traps must cover at least ROUNDED, COMP-3 / packed decimal, SIZE ERROR, truncation on MOVE, implied decimals (V), REDEFINES, signed fields. Fill `input_layout` from the FD record (0-based `start`, `length`, `pic`).
   - `translate` / `repair` / `one_shot` return only Python source following the I/O convention: one module with `def run(records: list[str]) -> list[str]`, using `cobol_decimal` for all arithmetic. Strip markdown fences from the answer. `repair` must show Gemini the previous code and the mismatches (input record, field, expected vs got).
   - Fill `Usage` on every call: total tokens from the response usage metadata, wall-clock seconds, and `cost_usd` as a `Decimal` from per-token prices in one constant table (no floats for money).
   - Map failures to `AIError`: HTTP 429 / quota exhausted -> `AIError('GEMINI_RATE_LIMIT', ..., retryable=True)`; 5xx, timeouts or network errors -> `AIError('GEMINI_UNAVAILABLE', ..., retryable=True)`. Retry twice with backoff before raising.
   - Keep the prompts in `backend/app/ai/prompts.py` as plain constants.
2. **`backend/app/runtime/cobol_decimal.py`**: the helper module the generated Python imports. Stdlib `decimal` only, and no float anywhere. It needs:
   - `parse_display(text, digits, scale, signed=False) -> Decimal` for zoned fields with implied decimals, e.g. PIC 9(7)V99 '000100000' -> 1000.00.
   - `compute(value, places, rounded=False, int_digits=None) -> Decimal`: ROUNDED is half away from zero, otherwise truncate toward zero. When `int_digits` is given and the result does not fit, raise `SizeError`.
   - `format_edited(value, pic) -> str` producing exactly what GnuCOBOL DISPLAYs for edited pictures such as `-9(7).99` and `9(5).99`.
   - Plus whatever else the prompts teach Gemini to use. Document every function in the module docstring; the prompts must describe this exact API.
   - Unit tests in `backend/tests/test_cobol_decimal.py` (pytest).
3. **`backend/samples/`**: at least 5 more synthetic (self-written, no confidential code) bank programs, one folder each with `program.cbl` and `input.txt`, following the I/O convention exactly like `backend/samples/interest/`. Cover: monthly fee with tiers, overdraft charge, compound interest with ROUNDED, a COMP-3 field, a case that hits SIZE ERROR, a MOVE that truncates. 100 to 500 records each. Include boundary values (zero, max, rounding .005 cases).
4. **`backend/tests/test_gemini_live.py`**: an opt-in test (skipped unless `GEMINI_API_KEY` is set) that runs analyze + translate on `samples/interest` and checks the result parses into the dataclasses and the code defines `run`.
5. **Deployment**: `backend/Dockerfile` (python:3.11-slim, `apt-get install -y gnucobol`, run `uvicorn app.main:app --host 0.0.0.0 --port 8080` from `backend/`), and `docs/DEPLOY.md` with Google Cloud Run steps (key from Secret Manager as `GEMINI_API_KEY`, never baked into the image).

## NOT MINE: do not create or edit
Ankit owns: `backend/app/main.py`, `api*.py`, `jobs*.py`, `pipeline.py`, `runners/`, `parity.py`, `evaluation.py`, `backend/app/ai/fake.py`, `backend/app/ai/interface.py`, `backend/app/ai/__init__.py`, `contract/`, and the whole frontend (`src/`, `tests/`). If you need a change there, write it down for Ankit instead of making it.

## Rules
- Exact decimals: never use float for money or COBOL numbers.
- Never claim in prompts, comments or UI text that the COBOL and Python are guaranteed equivalent. Say "verified on N test inputs".
- Only open-source or synthetic code and data. No confidential data.
- Never commit `.env` or keys. Run `ruff check backend` and `pytest backend` before each commit; commit in small commits.
- Windows uses CMD. In git use `--no-edit` for merges, and no interactive commands.

## Done means
- `pytest backend` passes (the live test may be skipped without a key).
- With a key set: `python -c "from app.ai import get_modernizer; m=get_modernizer(); print(type(m).__name__)"` run from `backend/` prints `GeminiModernizer`.
- Push branch `p2/gemini` and open a PR into `branch1` titled "Backend: Gemini modernizer, cobol_decimal, samples, deploy" and request Ankit as reviewer.
