# ParityLoop backend

FastAPI server for `contract/openapi.yaml`. It compiles the uploaded COBOL with GnuCOBOL, runs it on the input records, ports it to Python with a Modernizer (Gemini, or an offline fake), runs the Python on the same records, compares every output field as an exact decimal, and repairs the Python until the outputs match or `MAX_ATTEMPTS` runs out.

## Setup on Windows

1. GnuCOBOL through MSYS2 (once):
   ```
   winget install --id MSYS2.MSYS2 -e
   C:\msys64\usr\bin\bash.exe -lc "pacman -S --noconfirm mingw-w64-ucrt-x86_64-gnucobol mingw-w64-ucrt-x86_64-gcc"
   ```
   The server finds `C:\msys64\ucrt64\bin\cobc.exe` by itself, or set `COBC` in `backend/.env`.
2. Python 3.11+:
   ```
   cd backend
   python -m venv .venv
   .venv\Scripts\pip install -r requirements.txt
   copy .env.example .env
   ```
3. Put the Gemini key in `backend/.env` as `GEMINI_API_KEY`. Never commit `.env`. Without a key the offline fake is used; it can only port `samples/interest`.

On Linux / Cloud Run: `apt-get install gnucobol` instead of MSYS2.

## Run

From the repo root:
```
npm run backend        # API on http://localhost:8000
npm run dev:api        # frontend on http://localhost:5173 using the real API (no mocks)
```
`GET /api/v1/health` shows whether `cobc` was found and which AI is active.

## Evaluation (Compare page)

```
cd backend
.venv\Scripts\python -m app.evaluation
```
Runs the one-shot baseline and the full ParityLoop over every folder in `samples/` and saves `.work/evaluation.json`, which `GET /api/v1/evaluations/latest` serves.

## Tests and lint

```
npm run test:backend          # pytest, uses a temporary work folder
npm run test:e2e:api          # Playwright against the real backend (ports 8001 and 5174)
backend\.venv\Scripts\ruff check backend
```

## Behaviour worth knowing

- Jobs are saved to `.work/jobs.json` and survive a restart. A run that was in progress when the server stopped comes back as failed (`TIMEOUT`, "upload again").
- Each job keeps its input records and COBOL outputs in `.work/runs/<job_id>/`.
- When an attempt fails, up to 3 failing records are shrunk: numeric input fields get simpler values while COBOL and Python still disagree. Repair sees those minimal cases first, and the Parity page marks them as shrunk.
- An "edit" review is saved only if the edited code gives the COBOL outputs on every saved test input. Otherwise the request fails with `INVALID_INPUT` and names the first mismatch.

## Program I/O convention

See the docstring in `app/ai/interface.py`. In short: COBOL reads `INFILE` (line sequential, fixed width), and both COBOL and Python print one `FIELD=VALUE;FIELD=VALUE` line per record. The generated Python defines `run(records) -> list[str]`.

## Gemini

`app/ai/gemini.py` implements the Modernizer protocol with the google-genai SDK: JSON
responses with a schema, 3 tries with backoff on 429/5xx, and cost from a dated price
table (`PRICES`, list prices checked 2026-12-13; update it when Google changes them).
Prompts are in `app/ai/prompts.py`; the porting prompt includes the `cobol_decimal`
docstring, so the two stay in step.

## cobol_decimal

`app/runtime/cobol_decimal.py` is the only non-stdlib module generated code may import.
`tests/test_cobol_decimal.py` checks it character for character against GnuCOBOL output.

## Samples

`samples/<name>/program.cbl`, `input.txt` (from `python samples/make_inputs.py`) and a
hand-written `reference.py`. `tests/test_samples.py` checks every reference against
GnuCOBOL. Keep code within column 72: fixed-format COBOL ignores columns 73 to 80.
