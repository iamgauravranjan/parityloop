import type { components } from '../../api/types'

export const sampleJob: components['schemas']['Job'] = {
  job_id: 'sample-payroll',
  status: 'done',
  cobol_source: `IDENTIFICATION DIVISION.
PROGRAM-ID. PAYROLL.
DATA DIVISION.
WORKING-STORAGE SECTION.
01 HOURS-WORKED PIC 9(2).
01 HOURLY-RATE PIC 9(2)V99.
01 GROSS-PAY PIC 9(5)V99.
PROCEDURE DIVISION.
    MOVE 40 TO HOURS-WORKED.
    MOVE 25.50 TO HOURLY-RATE.
    COMPUTE GROSS-PAY = HOURS-WORKED * HOURLY-RATE.
    DISPLAY GROSS-PAY.`,
  python_code: `from decimal import Decimal

hours_worked = 40
hourly_rate = Decimal("25.50")
gross_pay = hours_worked * hourly_rate
print(gross_pay)`,
  rules: [
    {
      id: 'R-001',
      text: 'Declare the input and result fields with explicit picture clauses.',
      cobol_lines: [5, 6, 7],
      needs_review: false,
    },
    {
      id: 'R-002',
      text: 'Initialize hours worked and hourly rate before calculating gross pay.',
      cobol_lines: [9, 10],
      needs_review: false,
    },
    {
      id: 'R-003',
      text: 'Calculate gross pay by multiplying hours worked by the hourly rate.',
      cobol_lines: [11],
      needs_review: true,
      reason: 'Confirm whether overtime calculations are intentionally out of scope.',
    },
  ],
  traps: [
    { line: 11, type: 'Decimal rounding', severity: 'high' },
    { line: 5, type: 'Field width boundary', severity: 'low' },
  ],
}
