"""Reading the input file out of a COBOL source, and refusing what cannot be run."""

import pytest

from app.cobol_source import check_records_fit, normalize_format, read_input_file
from app.config import settings
from app.errors import ApiError
from app.validation import check_records

SAMPLES = sorted(p.parent for p in settings.samples_dir.glob('*/program.cbl'))


def program(
    record='05 A PIC X(3).', select='SELECT F ASSIGN TO "INFILE"\n ORGANIZATION LINE SEQUENTIAL.', body='DISPLAY A.'
):
    lines = [
        'IDENTIFICATION DIVISION.',
        'PROGRAM-ID. T.',
        'ENVIRONMENT DIVISION.',
        'INPUT-OUTPUT SECTION.',
        'FILE-CONTROL.',
        *select.split('\n'),
        'DATA DIVISION.',
        'FILE SECTION.',
        'FD F.',
        '01 R.',
        *record.split('\n'),
        'WORKING-STORAGE SECTION.',
        '01 WS-NAME PIC X(9) VALUE "DAILY.TXT".',
        'PROCEDURE DIVISION.',
        *body.split('\n'),
    ]
    return '\n'.join('       ' + line for line in lines)


def refusal(source, records=('AAA',)):
    with pytest.raises(ApiError) as err:
        check_records_fit(list(records), source, read_input_file(source))
    assert err.value.code == 'INVALID_INPUT'
    return err.value.message


@pytest.mark.parametrize('folder', SAMPLES, ids=lambda f: f.name)
def test_sample_layouts_fit_their_inputs(folder):
    source = (folder / 'program.cbl').read_text(encoding='utf-8')
    records = check_records((folder / 'input.txt').read_bytes(), 1_000_000)
    info = read_input_file(source)
    assert info.width == len(records[0])
    assert sum(i.length for i in info.items) == info.width
    check_records_fit(records, source, info)


def test_layout_with_redefines_occurs_and_signs():
    info = read_input_file(
        program(
            '05 A PIC X(4).\n05 B REDEFINES A PIC 9(4).\n05 G OCCURS 2.\n10 C PIC 99.\n10 D PIC X.\n'
            '05 E PIC S9(3)V99 SIGN LEADING SEPARATE.'
        )
    )
    assert info.width == 4 + 6 + 6
    assert [i.name for i in info.items if i.overlaid] == ['A', 'B']
    assert (info.items[-1].name, info.items[-1].start) == ('E', 10)


@pytest.mark.parametrize(
    ('select', 'assign', 'line_sequential'),
    [
        ('SELECT F ASSIGN TO TRANIN.', 'TRANIN', False),
        ('SELECT F ASSIGN TO "TXN.DAT" ORGANIZATION IS LINE SEQUENTIAL.', 'TXN.DAT', True),
        ('SELECT OPTIONAL F ASSIGN DYNAMIC WS-NAME\n LINE SEQUENTIAL.', 'DAILY.TXT', True),
    ],
)
def test_file_name_and_organization(select, assign, line_sequential):
    info = read_input_file(program(select=select))
    assert (info.assign, info.line_sequential) == (assign, line_sequential)


@pytest.mark.parametrize(
    ('change', 'words'),
    [
        ({'select': 'CONTINUE.'}, 'reads no input file'),
        ({'select': 'SELECT F ASSIGN TO "A".\nSELECT G ASSIGN TO "B".'}, 'uses 2 files'),
        ({'select': 'SELECT F ASSIGN TO "A" ORGANIZATION IS INDEXED.'}, 'INDEXED'),
        ({'select': 'SELECT F ASSIGN TO "/data/in.txt".'}, 'fixed path'),
        ({'body': 'EXEC SQL SELECT 1 END-EXEC.\nDISPLAY A.'}, 'EXEC SQL'),
        ({'body': 'OPEN OUTPUT F.\nDISPLAY A.'}, 'writes to a file'),
        ({'body': 'STOP RUN.'}, 'never uses DISPLAY'),
        ({'record': 'COPY CUSTREC.'}, 'copybook CUSTREC'),
        ({'record': '05 A PIC S9(5) COMP-3.'}, 'binary or packed field (A)'),
    ],
)
def test_unsupported_programs_say_why(change, words):
    assert words in refusal(program(**change))


def test_words_inside_strings_and_comments_are_not_code():
    source = program(body='DISPLAY "EXEC SQL. OPEN OUTPUT" A.')
    source += '\n      * COPY NOTHING.  EXEC SQL'
    assert read_input_file(source).width == 3


def test_input_that_does_not_fit_names_the_line_and_field():
    source = program('05 A PIC X(2).\n05 AMT PIC 9(3)V99.\n05 S PIC S9(3).')
    fits = ['AB12345123', 'AB  34512p', 'AB     12C']
    check_records_fit(fits, source, read_input_file(source))
    assert 'Line 2' in (message := refusal(source, ['AB12345123', 'AB1x345123']))
    assert '"1x345" in AMT (columns 3-7)' in message
    assert '10-character records' in refusal(source, ['AB12345'])
    # A program that tests its own data gets the bad record as a test case.
    own_check = source + '\n           IF AMT IS NUMERIC DISPLAY A.'
    check_records_fit(['AB1x345123'], own_check, read_input_file(own_check))


def test_free_format_is_recognised():
    free = 'IDENTIFICATION DIVISION.\nPROGRAM-ID. X.\nPROCEDURE DIVISION.\n'
    marked = normalize_format(free)
    assert marked.startswith('       >>SOURCE FORMAT IS FREE\n')
    assert normalize_format(marked) == marked
    assert normalize_format(program()) == program()
