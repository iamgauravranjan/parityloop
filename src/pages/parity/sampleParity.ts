import type { components } from '../../api/types'

export const sampleParity: components['schemas']['Parity'] = {
  records: 500,
  matched: 497,
  failures: [
    { record: 28, field: 'AMOUNT', expected: '12.34', got: '12.33', shrunk: true },
    { record: 145, field: 'TAX', expected: '2.00', got: '2.01', shrunk: false },
    { record: 392, field: 'BALANCE', expected: '0.10', got: '0.11', shrunk: false },
  ],
}
