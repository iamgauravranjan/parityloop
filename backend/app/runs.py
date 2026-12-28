"""What one run produced: its records, every program's outputs and the logic report, kept in the database.

The input records are also written to files, because the programs under test read files. Those are
working copies and are written again from the database when an edited port has to be checked later.
"""

from __future__ import annotations

import json
from pathlib import Path

from .config import Settings
from .db import Database, database_path, open_database
from .models import LogicReport, RecordOutput, RunOutputs


class RunFiles:
    def __init__(self, folder: Path, job_id: str, db: Database) -> None:
        self.folder, self.job_id, self.db = folder, job_id, db

    @property
    def input_path(self) -> Path:
        return self.folder / 'input.txt'

    @property
    def generated_path(self) -> Path:
        return self.folder / 'generated.txt'

    def _write(self, path: Path, lines: list[str]) -> None:
        self.folder.mkdir(parents=True, exist_ok=True)
        path.write_text('\n'.join(lines) + '\n', encoding='utf-8', newline='\n')

    def save_records(self, records: list[str]) -> None:
        self._write(self.input_path, records)
        with self.db.use() as c:
            c.executemany(
                'INSERT OR REPLACE INTO records (job_id, record, input) VALUES (?, ?, ?)',
                [(self.job_id, n, line) for n, line in enumerate(records, 1)],
            )

    def save_expected(self, lines: list[str]) -> None:
        with self.db.use() as c:
            c.executemany(
                'UPDATE records SET cobol = ? WHERE job_id = ? AND record = ?',
                [(line, self.job_id, n) for n, line in enumerate(lines, 1)],
            )

    def save_generated(self, records: list[str]) -> None:
        self._write(self.generated_path, records)

    def restore_files(self) -> None:
        """Writes the input files again from the database, for running a port after the original run."""
        self._write(self.input_path, self.records())
        report = self.logic()
        if report and report.generated:
            self._write(self.generated_path, [row.input for row in report.generated.rows])

    def _save_report(self, kind: str, data: str) -> None:
        with self.db.use() as c:
            c.execute('INSERT OR REPLACE INTO reports (job_id, kind, data) VALUES (?, ?, ?)', (self.job_id, kind, data))

    def _report(self, kind: str) -> str | None:
        with self.db.use() as c:
            row = c.execute('SELECT data FROM reports WHERE job_id = ? AND kind = ?', (self.job_id, kind)).fetchone()
        return row['data'] if row else None

    def save_outputs(self, outputs: RunOutputs) -> None:
        columns = 'record input cobol python java match java_match diff_fields java_diff_fields'.split()
        lists = ('diff_fields', 'java_diff_fields')
        rows = []
        for row in outputs.rows:
            values = row.model_dump()
            rows.append(
                [self.job_id]
                + [json.dumps(values[k]) if k in lists and values[k] is not None else values[k] for k in columns]
            )
        with self.db.use() as c:
            c.executemany(
                f'INSERT OR REPLACE INTO records (job_id, {", ".join(columns)}) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)',
                rows,
            )
            self._save_report('outputs', outputs.model_dump_json(exclude={'rows'}))

    def outputs(self) -> RunOutputs | None:
        with self.db.use() as c:
            totals = self._report('outputs')
            if totals is None:
                return None
            found = c.execute('SELECT * FROM records WHERE job_id = ? ORDER BY record', (self.job_id,)).fetchall()
        rows = []
        for row in found:
            values = dict(row)
            values.pop('job_id')
            for key in ('diff_fields', 'java_diff_fields'):
                values[key] = json.loads(values[key]) if values[key] is not None else None
            rows.append(RecordOutput.model_validate(values))
        return RunOutputs(**json.loads(totals), rows=rows)

    def save_logic(self, report: LogicReport) -> None:
        self._save_report('logic', report.model_dump_json())

    def logic(self) -> LogicReport | None:
        data = self._report('logic')
        return LogicReport.model_validate_json(data) if data else None

    def _column(self, name: str) -> list[str | None]:
        with self.db.use() as c:
            found = c.execute(f'SELECT {name} FROM records WHERE job_id = ? ORDER BY record', (self.job_id,))
            return [row[0] for row in found]

    def records(self) -> list[str]:
        return [line or '' for line in self._column('input')]

    def expected(self) -> list[str]:
        return [line or '' for line in self._column('cobol')]

    def exists(self) -> bool:
        lines = self._column('cobol')
        return bool(lines) and None not in lines


def run_files(job_id: str, settings: Settings) -> RunFiles:
    folder = settings.work_dir / 'runs' / job_id
    return RunFiles(folder, job_id, open_database(database_path(settings.work_dir)))
