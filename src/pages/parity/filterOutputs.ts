import type { RecordOutput } from '../../api/schemas'

export type OutputPart = { text: string; differs: boolean }

// 'A=1;B=2' -> parts that keep the original spacing, marking the fields that differ.
export function splitLine(line: string, diffFields: string[]): OutputPart[] {
  return line.split(';').map((text) => ({
    text,
    differs: diffFields.includes(text.includes('=') ? text.slice(0, text.indexOf('=')).trim() : '_'),
  }))
}

export function filterOutputs(rows: RecordOutput[], search: string, onlyMismatches: boolean): RecordOutput[] {
  const needle = search.trim().toLowerCase()
  return rows.filter((row) => {
    if (onlyMismatches && row.match && row.java_match !== false) return false
    if (needle === '') return true
    if (needle.startsWith('#')) return String(row.record) === needle.slice(1)
    return [row.input, row.cobol, row.python, row.java].some((text) => text?.toLowerCase().includes(needle))
  })
}
