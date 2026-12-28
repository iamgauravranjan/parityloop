import type { RecordOutput } from '../../api/schemas'

export type OutputPoint = { record: number; cobol: number; python: number | null }

const AMOUNT = /^[+-]?\s*[\d,]*\.\d+[+-]?$/

function fields(line: string | null | undefined): Map<string, string> {
  const found = new Map<string, string>()
  for (const part of (line ?? '').split(';')) {
    const at = part.indexOf('=')
    if (at > 0) found.set(part.slice(0, at).trim(), part.slice(at + 1).trim())
  }
  return found
}

// For drawing only: the comparison itself is done on the server with exact decimals.
function amount(text: string | undefined): number | null {
  if (text === undefined || !AMOUNT.test(text)) return null
  const size = Number(text.replace(/[+\-,\s]/g, ''))
  return text.includes('-') ? -size : size
}

/** Output fields that hold a decimal amount in every record; ids and codes are left out. */
export function amountFields(rows: RecordOutput[]): string[] {
  if (rows.length === 0) return []
  const lines = rows.map((row) => fields(row.cobol))
  return [...lines[0].keys()].filter((name) => lines.every((line) => amount(line.get(name)) !== null))
}

export function outputSeries(rows: RecordOutput[], field: string): OutputPoint[] {
  return rows.map((row) => ({
    record: row.record,
    cobol: amount(fields(row.cobol).get(field)) ?? 0,
    python: amount(fields(row.python).get(field)),
  }))
}
