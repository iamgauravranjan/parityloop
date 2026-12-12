import { describe, expect, it } from 'vitest'
import { sumDecimals } from './sumDecimals'

describe('sumDecimals', () => {
  it('adds money strings exactly', () => {
    expect(sumDecimals(['0.0030', '0.0040', '0.0042'])).toBe('0.0112')
    expect(sumDecimals(['0.1', '0.2'])).toBe('0.3')
  })

  it('keeps the widest number of decimal places', () => {
    expect(sumDecimals(['1.5', '2.25'])).toBe('3.75')
    expect(sumDecimals(['10', '0.05'])).toBe('10.05')
  })

  it('handles negatives and an empty list', () => {
    expect(sumDecimals(['1.00', '-2.50'])).toBe('-1.50')
    expect(sumDecimals([])).toBe('0')
  })
})
