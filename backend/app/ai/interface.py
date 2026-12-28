"""Shared contract between the job pipeline (Ankit) and the Gemini modernizer (P2).

Change this file only by agreement: both sides code against it.

How a job uses a Modernizer:
  1. analyze(cobol)                       -> rules, traps, input layout
  2. translate(cobol, analysis)           -> first Python port (attempt 1)
  3. run COBOL and Python on the same records, compare outputs
  4. repair(cobol, analysis, code, mismatches) -> next attempt, until outputs match
     or MAX_ATTEMPTS is reached

Program I/O convention (COBOL programs and generated Python must both follow it):
  * Input: a line-sequential text file, one fixed-width record per line.
    COBOL reads it with  SELECT IN-FILE ASSIGN TO "INFILE" ORGANIZATION LINE SEQUENTIAL.
    (the runner points the INFILE environment variable at the uploaded file).
  * Output: exactly one stdout line per input record, in input order, formatted as
    FIELD=VALUE;FIELD=VALUE  for example  ACCOUNT=ACCT001;INTEREST=0004.17
    A value that is a number is compared as an exact decimal (0004.17 equals 4.17);
    anything else (for example SIZE-ERROR) is compared as an exact string.
  * Generated Python is one module that defines
        def run(records: list[str]) -> list[str]
    taking the input lines (without newlines) and returning the output lines.
    It may import only the standard library and `cobol_decimal`
    (backend/app/runtime/cobol_decimal.py), never float for money.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Literal, Protocol

Severity = Literal['low', 'medium', 'high']
AIErrorCode = Literal['GEMINI_RATE_LIMIT', 'GEMINI_UNAVAILABLE']


@dataclass
class Usage:
    tokens: int = 0
    seconds: float = 0.0
    cost_usd: Decimal = Decimal('0')


@dataclass
class Rule:
    id: str  # 'r1', 'r2', ...
    text: str  # plain-language business rule
    cobol_lines: list[int]  # 1-based line numbers in the uploaded COBOL
    needs_review: bool  # True when a human should check this rule
    reason: str | None = None  # why it needs review, when it does


@dataclass
class Trap:
    line: int  # 1-based COBOL line
    type: str  # e.g. 'ROUNDED', 'COMP-3', 'SIZE ERROR', 'TRUNCATION', 'REDEFINES'
    severity: Severity


@dataclass
class InputField:
    name: str  # COBOL field name, e.g. 'BALANCE'
    start: int  # 0-based offset in the record
    length: int  # characters in the record
    pic: str  # PIC clause as written, e.g. 'S9(7)V99'


@dataclass
class Analysis:
    rules: list[Rule]
    traps: list[Trap]
    input_layout: list[InputField] = field(default_factory=list)  # may be empty
    usage: Usage = field(default_factory=Usage)


@dataclass
class Translation:
    python_code: str  # a module defining run(records) as described above
    usage: Usage = field(default_factory=Usage)
    java_code: str | None = None


@dataclass
class Mismatch:
    record: int  # 1-based record number
    field: str
    input_record: str  # the raw input line
    expected: str  # COBOL output value
    got: str  # Python output value


class AIError(Exception):
    """Raised by a Modernizer when the AI service fails. The pipeline maps it to the API error."""

    def __init__(self, code: AIErrorCode, message: str, retryable: bool = True) -> None:
        super().__init__(message)
        self.code: AIErrorCode = code
        self.message = message
        self.retryable = retryable


class Modernizer(Protocol):
    model_name: str  # shown in the UI, e.g. the Gemini model id

    def analyze(self, cobol_source: str) -> Analysis: ...

    def translate(self, cobol_source: str, analysis: Analysis) -> Translation: ...

    def repair(
        self,
        cobol_source: str,
        analysis: Analysis,
        previous_code: str,
        mismatches: list[Mismatch],
    ) -> Translation: ...

    def translate_java(self, cobol_source: str, analysis: Analysis) -> Translation: ...

    def repair_java(
        self,
        cobol_source: str,
        analysis: Analysis,
        previous_code: str,
        mismatches: list[Mismatch],
        compile_error: str | None = None,
    ) -> Translation: ...

    def one_shot(self, cobol_source: str) -> Translation:
        """Baseline for the evaluation: translate with no analysis and no repair."""
        ...
