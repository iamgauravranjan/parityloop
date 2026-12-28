// The bundled samples, imported as text straight from backend/samples. All input data is made up;
// cardint is adapted from AWS CardDemo (Apache-2.0), the other programs are ours.
import atmCobol from '../../../backend/samples/atm/program.cbl?raw'
import atmInput from '../../../backend/samples/atm/input.txt?raw'
import cardintCobol from '../../../backend/samples/cardint/program.cbl?raw'
import cardintInput from '../../../backend/samples/cardint/input.txt?raw'
import ccdueCobol from '../../../backend/samples/ccdue/program.cbl?raw'
import ccdueInput from '../../../backend/samples/ccdue/input.txt?raw'
import chequeCobol from '../../../backend/samples/cheque/program.cbl?raw'
import chequeInput from '../../../backend/samples/cheque/input.txt?raw'
import emiCobol from '../../../backend/samples/emi/program.cbl?raw'
import emiInput from '../../../backend/samples/emi/input.txt?raw'
import minbalCobol from '../../../backend/samples/minbal/program.cbl?raw'
import minbalInput from '../../../backend/samples/minbal/input.txt?raw'
import rdCobol from '../../../backend/samples/rd/program.cbl?raw'
import rdInput from '../../../backend/samples/rd/input.txt?raw'
import tdsCobol from '../../../backend/samples/tds/program.cbl?raw'
import tdsInput from '../../../backend/samples/tds/input.txt?raw'

export type Sample = {
  id: string
  title: string
  trap: string
  cobol: string
  input: string
}

export const samples: Sample[] = [
  {
    id: 'cardint',
    title: 'Card interest (AWS CardDemo)',
    trap: 'Open source, adapted. Last account is never updated',
    cobol: cardintCobol,
    input: cardintInput,
  },
  { id: 'tds', title: 'TDS on FD interest', trap: 'Rounded twice: to the paisa, then the rupee', cobol: tdsCobol, input: tdsInput },
  { id: 'emi', title: 'Loan EMI', trap: 'Growth factor truncated every month', cobol: emiCobol, input: emiInput },
  { id: 'ccdue', title: 'Credit card dues', trap: 'Signed balance, 200 floor, late-fee slabs', cobol: ccdueCobol, input: ccdueInput },
  { id: 'rd', title: 'RD maturity', trap: 'Quarterly ROUNDED, broken quarter truncated', cobol: rdCobol, input: rdInput },
  { id: 'atm', title: 'ATM charges', trap: 'Free limits by bank and city, padded status', cobol: atmCobol, input: atmInput },
  { id: 'cheque', title: 'Cheque bounce', trap: 'High digit lost before the cap', cobol: chequeCobol, input: chequeInput },
  { id: 'minbal', title: 'Minimum balance fee', trap: '6% of shortfall, capped by area, GST', cobol: minbalCobol, input: minbalInput },
]

export function recordCount(text: string): number {
  return text.split('\n').filter((line) => line.trim() !== '').length
}

export function sampleFiles(sample: Sample): { cobolFile: File; inputFile: File } {
  return {
    cobolFile: new File([sample.cobol], `${sample.id}.cbl`, { type: 'text/plain' }),
    inputFile: new File([sample.input], `${sample.id}-input.txt`, { type: 'text/plain' }),
  }
}
