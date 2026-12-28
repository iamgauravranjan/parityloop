"""The SQLite database: runs, what every program printed for every record, reports and the activity history."""

from __future__ import annotations

import sqlite3
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    job_id TEXT NOT NULL UNIQUE,
    created_by TEXT,               -- the name typed at sign-in
    created_by_key TEXT,           -- the same name, case-folded, for looking up one person's runs
    active INTEGER NOT NULL,       -- 1 while the Python or the Java port is still running
    summary TEXT NOT NULL,         -- JSON: one row of the runs list
    data TEXT NOT NULL             -- JSON: the whole job, with code, rules, traps, attempts and decision
);
CREATE INDEX IF NOT EXISTS runs_by_person ON runs (created_by_key);

CREATE TABLE IF NOT EXISTS records (  -- one row per uploaded record, with all three outputs
    job_id TEXT NOT NULL,
    record INTEGER NOT NULL,
    input TEXT NOT NULL,
    cobol TEXT,
    python TEXT,
    java TEXT,
    match INTEGER,
    java_match INTEGER,
    diff_fields TEXT,
    java_diff_fields TEXT,
    PRIMARY KEY (job_id, record)
) WITHOUT ROWID;

CREATE TABLE IF NOT EXISTS reports (  -- JSON: totals of the outputs; logic, branch, boundary and trap report
    job_id TEXT NOT NULL,
    kind TEXT NOT NULL,
    data TEXT NOT NULL,
    PRIMARY KEY (job_id, kind)
) WITHOUT ROWID;

CREATE TABLE IF NOT EXISTS activity (  -- only ever added to
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    at TEXT NOT NULL,
    person TEXT,
    action TEXT NOT NULL,
    job_id TEXT NOT NULL,
    program TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL) WITHOUT ROWID;
"""


class Database:
    """One connection shared by the request and run threads, one user at a time."""

    def __init__(self, path: Path | None) -> None:
        if path is not None:
            path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._connection = sqlite3.connect(path or ':memory:', check_same_thread=False, timeout=10)
        self._connection.row_factory = sqlite3.Row
        self._connection.execute('PRAGMA journal_mode = WAL')
        self._connection.executescript(SCHEMA)

    @contextmanager
    def use(self) -> Iterator[sqlite3.Connection]:
        """Everything inside is saved together, or not at all when it fails."""
        with self._lock:
            if self._connection.in_transaction:  # nested: the outer block saves
                yield self._connection
                return
            with self._connection:
                self._connection.execute('BEGIN IMMEDIATE')
                yield self._connection


_open: dict[Path, Database] = {}
_open_lock = threading.Lock()


def open_database(path: Path) -> Database:
    path = path.resolve()
    with _open_lock:
        if path not in _open:
            _open[path] = Database(path)
        return _open[path]


def database_path(work_dir: Path) -> Path:
    return work_dir / 'parityloop.db'
