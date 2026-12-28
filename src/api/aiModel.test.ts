import { expect, test } from 'vitest'
import { isOffline, modelLabel } from './aiModel'

test('offline runs, old and new, get the same clear label', () => {
  for (const model of ['offline-fake (no Gemini key)', 'Offline practice mode (not Gemini)']) {
    expect(isOffline(model)).toBe(true)
    expect(modelLabel(model)).toBe('Offline practice mode (not Gemini)')
  }
})

test('a Gemini model keeps its own name', () => {
  expect(isOffline('gemini-3.8-flash')).toBe(false)
  expect(modelLabel('gemini-3.8-flash')).toBe('gemini-3.8-flash')
  expect(isOffline(undefined)).toBe(false)
})
