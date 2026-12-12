// Adds decimal strings such as '0.0030' exactly, without floating point.
export function sumDecimals(values: string[]): string {
  const places = Math.max(0, ...values.map((v) => v.split('.')[1]?.length ?? 0))
  let total = 0n
  for (const value of values) {
    const negative = value.startsWith('-')
    const [whole, fraction = ''] = value.replace(/^[-+]/, '').split('.')
    const scaled = BigInt((whole || '0') + fraction.padEnd(places, '0'))
    total += negative ? -scaled : scaled
  }
  const sign = total < 0n ? '-' : ''
  const digits = (total < 0n ? -total : total).toString().padStart(places + 1, '0')
  if (places === 0) return sign + digits
  return `${sign}${digits.slice(0, -places)}.${digits.slice(-places)}`
}
