import type { Parity, RunOutputs, Verification, VerifyTarget } from '../schemas'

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

// The real server starts programs here; the mock only has the same shape.
export function mockVerification(parity: Parity, target: VerifyTarget, ownRecord?: string): Verification {
  const outputs = mockOutputs(parity)
  const all = outputs.rows.map((row) => ({
    record: row.record,
    input: row.input,
    cobol: row.cobol,
    output: target === 'java' ? (row.java ?? null) : row.python,
    match: target === 'java' || row.match,
    diff_fields: target === 'java' ? [] : row.diff_fields,
    own: false,
  }))
  const rows = all.filter((row) => row.record <= 5 || !row.match)
  if (ownRecord) {
    const line = 'account=OWN;interest=1.00'
    rows.push({ record: parity.records + 1, input: ownRecord, cobol: line, output: line, match: true, diff_fields: [], own: true })
  }
  const own = ownRecord ? 1 : 0
  const labels = ['Compile the COBOL', 'Run the COBOL', ...(target === 'java' ? ['Compile the Java', 'Run the Java'] : ['Run the Python'])]
  return {
    target,
    checked_at: new Date().toISOString(),
    changed: false,
    code_sha256: '0'.repeat(64),
    cobol_runtime: 'mock COBOL compiler',
    port_runtime: `mock ${target}`,
    records: parity.records + own,
    matched: (target === 'java' ? parity.records : parity.matched) + own,
    error: null,
    steps: labels.map((label, index) => ({
      label,
      command: 'mock command',
      pid: 1000 + index,
      started_at: new Date().toISOString(),
      seconds: 0.1,
      exit_code: 0,
    })),
    rows,
  }
}
