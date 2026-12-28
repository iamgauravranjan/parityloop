// Quick checks in the browser before upload. The server repeats them and has the final say.

type Entry = { level: number; name: string; size: number; times: number; redefines: string | null }

function picLength(pic: string): number {
  return pic.replace(/(.)\((\d+)\)/g, (_, ch: string, n: string) => ch.repeat(Number(n))).replace(/[SVP]/g, '').length
}

function codeText(source: string): string {
  const free =
    />>\s*(SOURCE\s+)?(FORMAT\s+)?(IS\s+)?FREE/i.test(source) ||
    /^ {0,6}(IDENTIFICATION|ID|ENVIRONMENT|DATA|PROCEDURE)\s+DIVISION/im.test(source)
  return source
    .split(/\r?\n/)
    .filter((line) => !line.includes('>>') && (free || !'*/Dd'.includes(line[6] || ' ')))
    .map((line) => (free ? line : line.slice(7, 72)).replace(/\*>.*$/, ''))
    .join('\n')
    .replace(/"[^"]*"|'[^']*'/g, (text) => '~'.repeat(text.length))
    .toUpperCase()
}

// Width in characters of the record the program reads, or null when it cannot be worked out here.
export function programRecordWidth(source: string): number | null {
  const section = /\bFILE\s+SECTION\s*\.([\s\S]*?)(?:\b[\w-]+\s+SECTION\b|\bPROCEDURE\s+DIVISION\b)/.exec(codeText(source))
  if (!section) return null
  const records: Entry[][] = []
  for (const sentence of section[1].split(/\.(?=\s|$)/)) {
    const match = /^(\d{1,2})\s+(.*)$/.exec(sentence.trim().replace(/\s+/g, ' '))
    if (!match) continue
    const level = Number(match[1])
    const rest = match[2]
    if (level === 88) continue
    if (level === 66 || level === 78) return null
    if (/\b(COMP|COMPUTATIONAL|PACKED-DECIMAL|BINARY)\b/.test(rest) || /\bOCCURS\s+\d+\s+TO\b/.test(rest)) return null
    const pic = /\bPIC(?:TURE)?\s+(?:IS\s+)?(\S+)/.exec(rest)
    if (level === 1) records.push([])
    records.at(-1)?.push({
      level,
      name: rest.split(' ')[0],
      size: pic ? picLength(pic[1]) + (rest.includes('SEPARATE') ? 1 : 0) : 0,
      times: Number(/\bOCCURS\s+(\d+)/.exec(rest)?.[1] ?? 1),
      redefines: /\bREDEFINES\s+(\S+)/.exec(rest)?.[1] ?? null,
    })
  }

  function measure(entries: Entry[], index: number): [length: number, next: number] {
    const entry = entries[index]
    let length = entry.size
    let next = index + 1
    const starts = new Map<string, number>()
    while (next < entries.length && entries[next].level > entry.level) {
      const child = entries[next]
      const at = child.redefines === null ? length : (starts.get(child.redefines) ?? length)
      starts.set(child.name, at)
      const [size, after] = measure(entries, next)
      length = Math.max(length, at + size)
      next = after
    }
    return [length * entry.times, next]
  }

  const widths = records.map((entries) => measure(entries, 0)[0])
  const width = Math.max(0, ...widths)
  return width > 0 ? width : null
}

export type RecordCheck = { ok: boolean; message: string }

export function checkRecords(input: string, programWidth: number | null): RecordCheck {
  const lines = input.replace(/^\uFEFF/, '').split(/\r?\n/)
  if (lines.at(-1) === '') lines.pop()
  if (lines.length === 0 || lines[0] === '') return { ok: false, message: 'The input file starts with an empty line.' }
  const width = lines[0].length
  const odd = lines.findIndex((line) => line.length !== width)
  if (odd !== -1) {
    return {
      ok: false,
      message: `Line ${odd + 1} is ${lines[odd].length} characters wide, but line 1 is ${width}. Every record must have the same width.`,
    }
  }
  if (programWidth !== null && width !== programWidth) {
    return {
      ok: false,
      message: `These records are ${width} characters wide, but the COBOL program reads ${programWidth}-character records. Is this the right input file?`,
    }
  }
  const count = `${lines.length} ${lines.length === 1 ? 'record' : 'records'}, ${width} characters each`
  return { ok: true, message: programWidth === null ? `${count}.` : `${count}. This matches the program's record.` }
}
