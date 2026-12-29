# ParityLoop

**We know where COBOL hides money bugs. We test those spots first.**

ParityLoop ports COBOL banking logic (interest, fees, loans, TDS) to Python and Java with Gemini,
runs all the programs on the same input records and compares every output field as an exact decimal.
It repairs a port until the outputs match, and leaves the final call to a human reviewer.

Built for CODERED'26, Niveus Track 1, PS-1 "Verified AI Modernization of Legacy Code".

The result is "verified on N test inputs": evidence on the inputs that were run, not a proof
that the programs are equivalent on all inputs.

## What's new since Day 1

| Judges' feedback | What we built | Where to see it |
|---|---|---|
| Output for different or synthetic data | The input file name, record layout and file type are read from the COBOL itself, so it is no longer tied to our samples (see the note on new programs under Tests). Wrong widths, bad digits and unsupported programs get a clear message. | Upload page |
| A unique code-data matching feature | **COBOL trap scanner**: for each risky line we compile a copy of the COBOL that ignores the trap. The records whose output changes are the ones that can catch the bug. | Traps page |
| Logic-to-logic match | Every rule mapped to its COBOL and Python lines, branches exercised, and tests on both sides of each limit, all fed into the repair loop | Logic page |
| Fixes in the main code | All of the above runs in the normal upload flow | every run |

Also new:

- **Java** as a second target, checked against the same COBOL outputs (Code page).
- **Verify new code**: one click compiles and runs the COBOL and the Python or Java again from nothing, with an
  optional record you type yourself, and shows each process that was started (Verify new code page).
- **Test cases**: 72 cases with known answers for the 8 samples, worked out from the rules and not copied from a program.
  COBOL, Python and Java are run on them side by side, and you can add your own case (Test cases page).
- **All outputs on screen**: what COBOL, Python and Java printed for every record (Code and Parity pages).
- **Money impact**: what the first, unrepaired Python would have got wrong, in rupees (Overview).
- **Verification report** as a printable page or JSON (Overview).
- **Automatic backups** when Gemini runs out of quota or is busy, in this order: a second Gemini model
  (`GEMINI_BACKUP_MODEL`, default `gemini-3.1-flash-lite`), then the port Gemini made of the same program
  earlier ("cached"), then offline practice mode (bundled samples only, hand-written code, not Gemini).
  Whatever took over is named on every page of the run and in the report, and its code is run and compared
  with COBOL again. `PARITYLOOP_AI=gemini` turns the offline step off.

## Developer and Admin views, and the database

The app opens on a sign-in page: type a name and pick a role.

| | Developer | Admin |
| --- | --- | --- |
| Runs | Their own | Everyone's |
| In a run | Code, outputs, traps, logic, attempts, decision | The same, plus what it cost |
| Extra page | | Activity: totals per person, and who started, finished, accepted or rejected what |

The server applies these rules to every request. It is still a **demo sign-in, not security**: there is no password, so anyone can pick a name or the admin role. A real deployment would connect the bank's own sign-in. Use synthetic data only.

Everything about a run is kept in one SQLite database, `backend/.work/parityloop.db`: the code, rules, attempts and decision (`runs`), each uploaded record with its COBOL, Python and Java output (`records`), the output totals and the logic and trap report (`reports`), and the history (`activity`). Runs saved as files by older versions are imported on the first start; the old files are left as they were. Two things stay in files: ports saved for when Gemini is down, and evaluation results.

## How a run works

1. **Upload** a COBOL program and a file of fixed-width input records.
2. **Run the COBOL** with GnuCOBOL to get the expected outputs.
3. **Plan the tests**: find the IF / EVALUATE branches, numeric limits and traps in the COBOL, and
   generate extra inputs for the ones the uploaded data misses.
4. **Analyze** (Gemini): list the business rules in plain language and flag lines that are easy to port
   wrongly, such as ROUNDED, truncation, SIZE ERROR and signs.
5. **Translate** (Gemini): write a Python port using `cobol_decimal`, a small runtime that reproduces
   COBOL number semantics (tested against GnuCOBOL).
6. **Compare** every field of every record exactly. The port runs in a separate process with a time limit.
7. **Repair** (Gemini): failing records are shrunk to the simplest inputs that still fail and sent back
   with the expected and actual values, rarest trap first. Up to 3 attempts.
8. **Java**: steps 5 to 7 again for the Java port.
9. **Review**: a person accepts, edits or rejects the Python. An edit is saved only if it still matches
   COBOL on every input. The Java port is shown and checked, but the review decision covers the Python.

## Where Gemini is used

One model powers every AI feature: `GEMINI_MODEL` in `backend/.env`, default `gemini-3.5-flash-lite`. The
header of the app shows the model that is active.

| Feature | Gemini | Calls per run |
|---|---|---|
| Business rules, traps and record layout | yes | 1 |
| Python port | yes | 1 |
| Python repair | yes | 0 to 2 |
| Java port | yes | 1 |
| Java repair, including compile errors | yes | 0 to 2 |
| One-shot baseline for the Compare page | yes | only in the evaluation |
| Parity, trap scanner, branch coverage, boundary tests, shrinking, money impact, report | no: GnuCOBOL and our own code | 0 |

So a run makes 3 to 7 calls, plus retries when Gemini is busy. The free daily limit depends on the model (`gemini-3.8-flash`: 20 requests; Google does not publish the Flash-Lite figure, see aistudio.google.com/rate-limit). `GEMINI_THINKING` (low, medium, high) sets how long the model thinks; Flash-Lite defaults to medium.
Without a key an offline fake answers instead. It can only port the bundled samples, and the app shows a
banner while it is active.

## Run it locally (Windows)

Needs Node 22, Python 3.11, GnuCOBOL 3.2 (MSYS2: `pacman -S mingw-w64-ucrt-x86_64-gnucobol`) and, for the
Java port, a JDK 21 (`winget install Microsoft.OpenJDK.21`). Without a JDK the Python result still works and
the Code page says why there is no Java.

```powershell
npm install
```

```powershell
cd backend; py -3.11 -m venv .venv; .venv\Scripts\pip install -r requirements.txt; cd ..
```

Put your Gemini key in `backend\.env` (copy `backend\.env.example`, which explains every setting).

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
| `npm run test:backend` | backend: parity, shrinking, runners, API, Gemini client (scripted), traps, branch coverage, reports, cached fallback, both runtimes, every sample's reference port |
| `backend\.venv\Scripts\ruff check backend` | backend lint |

`tests/test_gemini_live.py` calls the real API; it runs only with `RUN_GEMINI_LIVE=1`.
`tests/programs/` holds four more programs that are not samples (gold loan, prepayment, locker rent, running
balance), to check that the COBOL side accepts programs it has not seen before. Porting them with live
Gemini has not been confirmed yet: `record_gemini.py` does that and saves the replies as a test.

## Samples

Eight programs in `backend/samples/`, each with made-up inputs and hand-written Python and Java
reference ports that match GnuCOBOL on every record. `cardint` is adapted from open source; the other
seven are our own:

| Folder | Program | What makes it hard to port |
|---|---|---|
| `cardint` | CARDINT | credit card interest from [AWS CardDemo](https://github.com/aws-samples/aws-mainframe-modernization-carddemo): truncated interest, signs stored in the last digit, totals carried between records, and a last account that is never updated |
| `tds` | TDSINT | TDS on FD interest: rounded twice (paisa, then rupee), limits for seniors and no PAN |
| `emi` | EMICALC | reducing-balance EMI, growth factor truncated to 8 decimals every month, term 0 as 1 |
| `ccdue` | CCMINDUE | signed SIGN LEADING SEPARATE balance, 5% with a 200 floor, EVALUATE late-fee slabs |
| `rd` | RDMATURE | recurring deposit: quarterly ROUNDED interest, a broken last quarter truncated |
| `atm` | ATMFEE | free-withdrawal limits by bank and city, decline fee, `PIC X(8)` status keeps its spaces |
| `cheque` | CHQBOUNCE | returned cheque: a penalty of 10,000+ silently loses its high digit before the cap |
| `minbal` | MINBAL | minimum-balance charge: 6% of the shortfall, capped by area, 18% GST |

`cardint` is a modified copy of CardDemo's `CBACT04C` under the Apache License 2.0. The changes are listed at the
top of the program, and the licence and notice are in its folder. The original uses indexed files, which
ParityLoop does not support, so they were joined into one text file.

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
- `backend/app/`: FastAPI service; `ai/` Gemini and the offline fake; `runners/` COBOL, Python and Java;
  `runtime/` the COBOL number helpers for both targets; `pipeline.py` the whole run; `parity.py` and `shrink.py`;
  `cobol_flow.py` and `coverage.py` branches and generated tests; `traps.py` the scanner; `logic.py` the rule map;
  `money.py`, `report.py`, `cache.py`, `evaluation.py`
- `tests/`, `tests-api/`: Playwright; `backend/tests/`: pytest

## Team

Gaurav Ranjan (lead), Ankit Kumar Singh, Dhruthi Ramesh, Shrishti Prasad.
