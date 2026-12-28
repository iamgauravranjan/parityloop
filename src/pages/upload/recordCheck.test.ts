import { describe, expect, it } from 'vitest'
import { samples } from './samples'
import { checkRecords, programRecordWidth } from './recordCheck'

const programs = import.meta.glob<string>('../../../backend/tests/programs/*/*.{cbl,txt}', {
  query: '?raw',
  import: 'default',
  eager: true,
})
const unseen = ['goldloan', 'locker', 'prepay', 'sweep'].map((id) => ({
  id,
  cobol: programs[`../../../backend/tests/programs/${id}/program.cbl`],
  input: programs[`../../../backend/tests/programs/${id}/input.txt`],
}))

describe('record width check', () => {
  it.each([...samples, ...unseen])('works out the record width of $id', ({ cobol, input }) => {
    const width = programRecordWidth(cobol)
    expect(width).toBe(input.split('\n')[0].length)
    expect(checkRecords(input, width).ok).toBe(true)
  })

  it('handles REDEFINES, OCCURS and separate signs', () => {
    const fd = (body: string) => `       DATA DIVISION.\n       FILE SECTION.\n       FD  F.\n${body}\n       PROCEDURE DIVISION.`
    const record = [
      '       01  R.',
      '           05 A PIC X(4).',
      '           05 B REDEFINES A PIC 9(4).',
      '           05 C OCCURS 3 TIMES PIC 99.',
      '           05 D PIC S9(3)V99 SIGN LEADING SEPARATE.',
    ].join('\n')
    expect(programRecordWidth(fd(record))).toBe(4 + 6 + 6)
    expect(programRecordWidth(fd('       01  R.\n           05 A PIC S9(5) COMP-3.'))).toBeNull()
    expect(programRecordWidth('no file section')).toBeNull()
  })

  it('explains what is wrong', () => {
    expect(checkRecords('AAA\r\nBB\r\n', null).message).toContain('Line 2 is 2 characters wide')
    expect(checkRecords('AAA\nBBB\n', 5).message).toContain('5-character records')
    expect(checkRecords('AAA\nBBB', null)).toEqual({ ok: true, message: '2 records, 3 characters each.' })
    expect(checkRecords('\n', null).ok).toBe(false)
  })
})
