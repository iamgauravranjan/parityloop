from app.parity import as_decimal, compare, parse_line, same_value


def test_parse_line_trims_values():
    assert parse_line('ACCOUNT=ACCT001;INTEREST= 0000041.67') == {'ACCOUNT': 'ACCT001', 'INTEREST': '0000041.67'}


def test_numbers_compare_as_exact_decimals():
    assert same_value('0004.17', '4.17')
    assert same_value('0010.25-', '-10.25')
    assert not same_value('10.25', '10.26')
    assert not same_value('0.1', '0.10000000000000001')
    assert same_value('SIZE-ERROR', 'SIZE-ERROR')
    assert as_decimal('abc') is None


def test_compare_counts_matches_and_lists_mismatches():
    records = ['r1', 'r2', 'r3']
    expected = ['A=1;B=2.00', 'A=2;B=3.00', 'A=3;B=4.00']
    got = ['A=1;B=2', 'A=2;B=3.01', 'A=3']
    result = compare(records, expected, got)
    assert result.parity.records == 3
    assert result.parity.matched == 1
    assert [(f.record, f.field, f.expected, f.got) for f in result.parity.failures] == [
        (2, 'B', '3.00', '3.01'),
        (3, 'B', '4.00', '(missing)'),
    ]
    assert result.mismatches[0].input_record == 'r2'
    assert not result.passed


def test_python_error_fails_every_record():
    result = compare(['r1', 'r2'], ['A=1', 'A=2'], [], python_error='ZeroDivisionError')
    assert result.parity.matched == 0
    assert result.parity.failures[0].got == 'ERROR: ZeroDivisionError'
