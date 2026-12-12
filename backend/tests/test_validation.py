import pytest

from app.errors import ApiError
from app.validation import check_cobol, check_records

COBOL = b'       IDENTIFICATION DIVISION.\n       PROCEDURE DIVISION.\n           STOP RUN.\n'


def test_records_must_share_one_width():
    assert check_records(b'AAA\r\nBBB\nCCC\n', 1000) == ['AAA', 'BBB', 'CCC']
    with pytest.raises(ApiError) as err:
        check_records(b'AAA\nBBB\nCC\n', 1000)
    assert err.value.code == 'INVALID_INPUT'
    assert 'line 3' in err.value.message


@pytest.mark.parametrize('data', [b'', b'\n', 'é'.encode('latin-1')])
def test_empty_or_binary_input_is_rejected(data):
    with pytest.raises(ApiError):
        check_records(data, 1000)


def test_cobol_checks():
    assert 'PROCEDURE DIVISION' in check_cobol('x.cbl', COBOL, 1000)
    for name, data in [('x.txt', COBOL), ('x.cbl', b'   '), ('x.cob', b'just text'), ('x.cbl', COBOL * 100)]:
        with pytest.raises(ApiError):
            check_cobol(name, data, 1000)
