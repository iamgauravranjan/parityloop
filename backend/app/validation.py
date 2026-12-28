"""Checks on uploaded files before a job starts."""

from __future__ import annotations

from .cobol_source import normalize_format
from .errors import ApiError

COBOL_EXTENSIONS = ('.cob', '.cbl', '.cobol')


def _as_text(data: bytes, what: str) -> str:
    try:
        text = data.decode('utf-8-sig')  # Notepad may add a byte order mark
    except UnicodeDecodeError as exc:
        raise ApiError('INVALID_INPUT', f'The {what} is not plain text (UTF-8).') from exc
    if '\x00' in text:
        raise ApiError('INVALID_INPUT', f'The {what} is not plain text.')
    return text


def check_cobol(filename: str, data: bytes, max_bytes: int) -> str:
    if not filename.lower().endswith(COBOL_EXTENSIONS):
        raise ApiError('INVALID_INPUT', 'The COBOL file must end with .cob, .cbl or .cobol.')
    if not data.strip():
        raise ApiError('INVALID_INPUT', 'The COBOL file is empty.')
    if len(data) > max_bytes:
        raise ApiError('INVALID_INPUT', 'The COBOL file is larger than 1 MB.')
    text = _as_text(data, 'COBOL file').replace('\r\n', '\n')
    if 'PROCEDURE DIVISION' not in text.upper():
        raise ApiError('INVALID_INPUT', 'The COBOL file has no PROCEDURE DIVISION.')
    return normalize_format(text)


def check_records(data: bytes, max_bytes: int) -> list[str]:
    """Returns the input records. All records must have the same width."""
    if len(data) > max_bytes:
        raise ApiError('INVALID_INPUT', 'The input file is larger than 1 MB.')
    text = _as_text(data, 'input file').replace('\r\n', '\n')
    records = text.split('\n')
    if records and records[-1] == '':
        records.pop()
    if not records:
        raise ApiError('INVALID_INPUT', 'The input file is empty.')
    width = len(records[0])
    if width == 0:
        raise ApiError('INVALID_INPUT', 'The input file starts with an empty record.')
    for number, record in enumerate(records, start=1):
        if not record.isascii():
            raise ApiError(
                'INVALID_INPUT',
                f'Line {number} of the input file has an accented or special character. Use plain ASCII text.',
            )
        if len(record) != width:
            raise ApiError(
                'INVALID_INPUT',
                f'The input file has records with the wrong width starting at line {number} '
                f'(expected {width} characters, found {len(record)}).',
            )
    return records
