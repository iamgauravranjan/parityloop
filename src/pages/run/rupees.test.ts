import { describe, expect, it } from 'vitest'
import { rupees } from './rupees'

describe('rupees', () => {
  it('groups digits the Indian way and keeps every decimal', () => {
    expect(rupees('0.00')).toBe('₹0.00')
    expect(rupees('1234567.50')).toBe('₹12,34,567.50')
  })

  it('is exact for amounts a float cannot hold', () => {
    // 90071992547409931 becomes ...932 as a float.
    expect(rupees('90071992547409931.01').replace(/,/g, '')).toBe('₹90071992547409931.01')
  })
})
