# ParityLoop

Verified AI modernization of legacy COBOL. ParityLoop ports COBOL banking logic (interest,
fees, loans, TDS) to Python with Gemini, runs both programs on the same input records, compares
every output field as an exact decimal, repairs the Python until the outputs match, and
leaves the final call to a human reviewer.

Built for CODERED'26, Niveus Track 1, PS-1 "Verified AI Modernization of Legacy Code".

## How a run works

1. **Upload** a COBOL program and a file of fixed-width input records.
2. **Analyze**: Gemini lists the business rules in plain language, flags lines that are easy
   to port wrongly (ROUNDED, truncation, SIZE ERROR, sign handling, edited output), and
   describes the record layout.
3. **Translate**: Gemini writes a Python port that uses `cobol_decimal`, a small runtime that
   reproduces COBOL number semantics (checked character for character against GnuCOBOL).
4. **Compare**: GnuCOBOL compiles and runs the original; the Python runs in a separate
   process with a time limit; every field of every record is compared exactly.
5. **Repair**: failing records are shrunk to the simplest inputs that still fail and sent
   back to Gemini with the expected and actual values. This repeats up to 3 attempts.
6. **Review**: a person reads the rules, the side-by-side code and the parity report, then
   accepts, edits or rejects. An edit is saved only if it still matches COBOL on every input.

The result is "verified on N test inputs": evidence on the inputs you supplied, not a proof
that the two programs are equivalent on all inputs.

## Run it locally (Windows)

Needs Node 22, Python 3.11 and GnuCOBOL 3.2 (MSYS2: `pacman -S mingw-w64-ucrt-x86_64-gnucobol`).

```powershell
npm install
```

```powershell
cd backend; py -3.11 -m venv .venv; .venv\Scripts\pip install -r requirements.txt; cd ..
```

Put your Gemini key in `backend\.env` (copy `backend\.env.example`). Without a key the
backend uses an offline fake that can only port the bundled samples.

```powershell
npm run backend
```

In a second terminal, the frontend against that backend:

```powershell
npm run dev:api
```

Open http://localhost:5173 and upload `backend/samples/emi/program.cbl` with
`backend/samples/emi/input.txt`. `npm run dev` runs the frontend on mock data instead.

## Tests

| Command | What it checks |
|---|---|
| `npm run build` | TypeScript and the production bundle |
| `npx vitest run` | frontend unit tests |
| `npx oxlint` | frontend lint |
| `npx playwright test` | UI flows against the mock API |
| `npm run test:e2e:api` | UI flows against the real backend and GnuCOBOL |
| `npm run test:backend` | backend: parity, shrinking, runners, API, Gemini client (scripted), `cobol_decimal` against GnuCOBOL, every sample's reference port |
| `backend\.venv\Scripts\ruff check backend` | backend lint |

`tests/test_gemini_live.py` calls the real API; it runs only with `RUN_GEMINI_LIVE=1`.

## Samples

Seven synthetic programs in `backend/samples/`, each with generated inputs and a
hand-written reference port that matches GnuCOBOL on every record:

| Folder | Program | What makes it hard to port |
|---|---|---|
| `tds` | TDSINT | TDS on FD interest: rounded twice (paisa, then rupee), limits for seniors and no PAN |
| `emi` | EMICALC | reducing-balance EMI, growth factor truncated to 8 decimals every month, term 0 as 1 |
| `ccdue` | CCMINDUE | signed SIGN LEADING SEPARATE balance, 5% with a 200 floor, EVALUATE late-fee slabs |
| `rd` | RDMATURE | recurring deposit: quarterly ROUNDED interest, a broken last quarter truncated |
| `atm` | ATMFEE | free-withdrawal limits by bank and city, decline fee, `PIC X(8)` status keeps its spaces |
| `cheque` | CHQBOUNCE | returned cheque: a penalty of 10,000+ silently loses its high digit before the cap |
| `minbal` | MINBAL | minimum-balance charge: 6% of the shortfall, capped by area, 18% GST |

All code and data in this repository are synthetic or open source.

## Evaluation

`cd backend; .venv\Scripts\python -m app.evaluation` runs a one-shot Gemini baseline (one
prompt, no analysis, no runtime library, no repair) against the full ParityLoop loop over
every sample, and the Compare page shows the result. See `docs/DEPLOY.md` for publishing it.

## Deploy

One container serves the frontend and the API: see [docs/DEPLOY.md](docs/DEPLOY.md)
(Cloud Run, key from Secret Manager).

## Layout

- `contract/openapi.yaml`: the REST contract (source of truth); `contract/fixtures/` mock data
- `src/`: React frontend (Vite, TanStack Query, Zod, Monaco, Recharts), MSW mocks in `src/api/mocks`
- `backend/app/`: FastAPI service; `ai/` Gemini and the offline fake; `runners/` COBOL and Python;
  `runtime/cobol_decimal.py`; `parity.py`, `shrink.py`, `pipeline.py`, `evaluation.py`
- `tests/`, `tests-api/`: Playwright; `backend/tests/`: pytest

## Team

Ankit (`ankit2607-16`) and P2 (`iamgauravranjan`).
