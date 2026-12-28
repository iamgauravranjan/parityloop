import { describe, expect, it } from 'vitest'
import fixture from '../../../contract/fixtures/outputs.json'
import { filterOutputs, splitLine } from './filterOutputs'

const numbers = (search: string, only = false) => filterOutputs(fixture.rows, search, only).map((r) => r.record)

describe('outputs panel filtering', () => {
  it('filters by mismatch, text and record number', () => {
    expect(numbers('')).toEqual([1, 2, 3])
    expect(numbers('', true)).toEqual([2, 3])
    expect(numbers('acct001')).toEqual([1])
    expect(numbers('#3')).toEqual([3])
    expect(numbers('acct001', true)).toEqual([])
  })

  it('marks only the fields that differ and keeps spacing', () => {
    expect(splitLine('ID=A;FEE=  1.00', ['FEE'])).toEqual([
      { text: 'ID=A', differs: false },
      { text: 'FEE=  1.00', differs: true },
    ])
    expect(splitLine('oops', ['_'])).toEqual([{ text: 'oops', differs: true }])
  })
})
