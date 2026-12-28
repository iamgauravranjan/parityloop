import { describe, expect, it } from 'vitest'
import { parseSession } from './session'

describe('parseSession', () => {
  it('reads a saved sign-in and trims the name', () => {
    expect(parseSession('{"name":" Asha ","role":"admin"}')).toEqual({ name: 'Asha', role: 'admin' })
  })

  it('treats anything else as signed out', () => {
    for (const raw of [null, '', 'nonsense', '{}', '{"name":"  ","role":"admin"}', '{"name":"Asha","role":"owner"}']) {
      expect(parseSession(raw)).toBeNull()
    }
  })
})
