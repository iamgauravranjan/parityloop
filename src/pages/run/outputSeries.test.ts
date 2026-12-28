import { describe, expect, it } from 'vitest'
import type { RecordOutput } from '../../api/schemas'
import { amountFields, outputSeries } from './outputSeries'

const row = (record: number, cobol: string, python: string | null) =>
  ({ record, input: '', cobol, python, match: cobol === python, diff_fields: [] }) as RecordOutput

const rows = [
  row(1, 'ACCT=00000000001;INTEREST=        12.50;STATUS=OK', 'ACCT=00000000001;INTEREST=        12.51;STATUS=OK'),
  row(2, 'ACCT=00000000002;INTEREST=     -1,250.75;STATUS=OK', null),
]

describe('output series', () => {
  it('keeps only fields that are amounts in every record', () => {
    expect(amountFields(rows)).toEqual(['INTEREST'])
    expect(amountFields([])).toEqual([])
  })

  it('reads signs and commas, and leaves a gap where Python printed nothing', () => {
    expect(outputSeries(rows, 'INTEREST')).toEqual([
      { record: 1, cobol: 12.5, python: 12.51 },
      { record: 2, cobol: -1250.75, python: null },
    ])
  })
})
