import type { Parity, RunOutputs } from '../schemas'

// Builds outputs that agree with a fixture's parity block: the listed failures differ, the rest match.
export function mockOutputs(parity: Parity): RunOutputs {
  const rows = Array.from({ length: parity.records }, (_, index) => {
    const record = index + 1
    const failures = parity.failures.filter((f) => f.record === record)
    const account = `ACCT${String(record).padStart(4, '0')}`
    const paise = record * 1250
    const input = `${account}${String(paise).padStart(9, '0')}00500`
    const same = (record * 0.05).toFixed(2)
    const line = (side: 'expected' | 'got') =>
      [`account=${account}`, ...(failures.length ? failures.map((f) => `${f.field}=${f[side]}`) : [`interest=${same}`])].join(';')
    return {
      record,
      input,
      cobol: line('expected'),
      python: line('got'),
      match: failures.length === 0,
      diff_fields: failures.map((f) => f.field),
      java: line('expected'),
      java_match: true,
      java_diff_fields: [],
    }
  })
  return { records: parity.records, matched: parity.matched, python_error: null, java_matched: parity.records, java_error: null, rows }
}
