// "1234567.50" -> "₹12,34,567.50", without turning the amount into a float.
export function rupees(amount: string): string {
  const [whole = '0', decimals] = amount.split('.')
  const grouped = new Intl.NumberFormat('en-IN').format(BigInt(whole))
  return `₹${grouped}${decimals ? `.${decimals}` : ''}`
}
