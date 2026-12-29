import type { OwnCase, Parity, RunOutputs, TestCaseList, TestReport, Verification, VerifyTarget } from '../schemas'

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

export const mockTestCases: TestCaseList = {
  cases: [
    { name: 'Ordinary interest', why: '5% of 100 is 5.', input: 'ACCT000100001000000500', expected: { account: 'ACCT0001', interest: '5.00' }, own: false },
    { name: 'Half a paisa rounds up', why: '5% of 20.10 is 1.005, which rounds to 1.01.', input: 'ACCT000200000201000500', expected: { account: 'ACCT0002', interest: '1.01' }, own: false },
  ],
  fields: ['account', 'interest'],
  sample_record: 'ACCT000100001000000500',
}

// The mock's programs answer the prepared cases, and 1.00 for a person's own case.
export function mockTestReport(pythonPasses: boolean, own?: OwnCase): TestReport {
  const cases = [...mockTestCases.cases, ...(own ? [{ name: 'Your test case', why: '', ...own, own: true }] : [])]
  const answer = (row: (typeof cases)[number], broken: boolean) => {
    const got: Record<string, string> = row.own ? { account: 'OWN', interest: '1.00' } : { ...row.expected }
    if (broken && !row.own && row.expected.interest === '1.01') got.interest = '1.00'
    const wrong = Object.keys(row.expected).filter((field) => got[field] !== row.expected[field])
    return { output: Object.entries(got).map(([k, v]) => `${k}=${v}`).join(';'), passed: wrong.length === 0, wrong_fields: wrong }
  }
  const results = cases.map((row) => ({
    case: row,
    outputs: { cobol: answer(row, false), python: answer(row, !pythonPasses), java: answer(row, false) },
  }))
  return {
    ran_at: new Date().toISOString(),
    programs: (['cobol', 'python', 'java'] as const).map((program) => ({
      program,
      passed: results.filter((row) => row.outputs[program].passed).length,
      total: cases.length,
      error: null,
    })),
    results,
    steps: ['Compile the COBOL', 'Run the COBOL', 'Run the Python', 'Compile the Java', 'Run the Java'].map((label, index) => ({
      label,
      command: 'mock command',
      pid: 1000 + index,
      started_at: new Date().toISOString(),
      seconds: 0.1,
      exit_code: 0,
    })),
  }
}
