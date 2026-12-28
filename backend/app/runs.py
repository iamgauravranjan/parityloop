"""Per-job files on disk: the input records and the COBOL outputs they produced.

Kept so an edited Python port can be checked later against the same COBOL results.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .config import Settings
from .models import LogicReport, RunOutputs


@dataclass
class RunFiles:
    folder: Path

    @property
    def input_path(self) -> Path:
        return self.folder / 'input.txt'

    @property
    def expected_path(self) -> Path:
        return self.folder / 'expected.txt'

    def save_records(self, records: list[str]) -> None:
        self.folder.mkdir(parents=True, exist_ok=True)
        self.input_path.write_text('\n'.join(records) + '\n', encoding='utf-8', newline='\n')

    def save_expected(self, lines: list[str]) -> None:
        self.expected_path.write_text('\n'.join(lines) + '\n', encoding='utf-8', newline='\n')

    @property
    def outputs_path(self) -> Path:
        return self.folder / 'outputs.json'

    def save_outputs(self, outputs: RunOutputs) -> None:
        self.outputs_path.write_text(outputs.model_dump_json(), encoding='utf-8')

    def outputs(self) -> RunOutputs | None:
        if not self.outputs_path.exists():
            return None
        return RunOutputs.model_validate_json(self.outputs_path.read_text(encoding='utf-8'))

    @property
    def generated_path(self) -> Path:
        return self.folder / 'generated.txt'

    def save_generated(self, records: list[str]) -> None:
        self.generated_path.write_text('\n'.join(records) + '\n', encoding='utf-8', newline='\n')

    @property
    def logic_path(self) -> Path:
        return self.folder / 'logic.json'

    def save_logic(self, report: LogicReport) -> None:
        self.logic_path.write_text(report.model_dump_json(), encoding='utf-8')

    def logic(self) -> LogicReport | None:
        if not self.logic_path.exists():
            return None
        return LogicReport.model_validate_json(self.logic_path.read_text(encoding='utf-8'))

    def records(self) -> list[str]:
        return _lines(self.input_path)

    def expected(self) -> list[str]:
        return _lines(self.expected_path)

    def exists(self) -> bool:
        return self.input_path.exists() and self.expected_path.exists()


def _lines(path: Path) -> list[str]:
    lines = path.read_text(encoding='utf-8').split('\n')
    if lines and lines[-1] == '':
        lines.pop()
    return lines


def run_files(job_id: str, settings: Settings) -> RunFiles:
    return RunFiles(settings.work_dir / 'runs' / job_id)
