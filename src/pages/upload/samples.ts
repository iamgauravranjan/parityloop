// The bundled synthetic samples, imported as text straight from backend/samples.
import compoundCobol from '../../../backend/samples/compound/program.cbl?raw'
import compoundInput from '../../../backend/samples/compound/input.txt?raw'
import depositCobol from '../../../backend/samples/deposit/program.cbl?raw'
import depositInput from '../../../backend/samples/deposit/input.txt?raw'
import fxCobol from '../../../backend/samples/fx/program.cbl?raw'
import fxInput from '../../../backend/samples/fx/input.txt?raw'
import interestCobol from '../../../backend/samples/interest/program.cbl?raw'
import interestInput from '../../../backend/samples/interest/input.txt?raw'
import loanCobol from '../../../backend/samples/loan/program.cbl?raw'
import loanInput from '../../../backend/samples/loan/input.txt?raw'
import overdraftCobol from '../../../backend/samples/overdraft/program.cbl?raw'
import overdraftInput from '../../../backend/samples/overdraft/input.txt?raw'
import tieredCobol from '../../../backend/samples/tiered/program.cbl?raw'
import tieredInput from '../../../backend/samples/tiered/input.txt?raw'

export type Sample = {
  id: string
  title: string
  trap: string
  cobol: string
  input: string
}

export const samples: Sample[] = [
  { id: 'interest', title: 'Savings interest', trap: 'ROUNDED monthly interest', cobol: interestCobol, input: interestInput },
  { id: 'loan', title: 'Loan instalments', trap: 'Truncation, overflow, last-instalment fix', cobol: loanCobol, input: loanInput },
  { id: 'fx', title: 'FX conversion fee', trap: 'ON SIZE ERROR, minimum fee', cobol: fxCobol, input: fxInput },
  { id: 'overdraft', title: 'Overdraft fee', trap: 'Signed input, EVALUATE, fee cap', cobol: overdraftCobol, input: overdraftInput },
  { id: 'compound', title: 'Compound interest', trap: 'Rounding every month', cobol: compoundCobol, input: compoundInput },
  { id: 'deposit', title: 'Deposit penalty', trap: 'DIVIDE ROUNDED, REMAINDER', cobol: depositCobol, input: depositInput },
  { id: 'tiered', title: 'Tiered interest', trap: '4-decimal slabs, $ output', cobol: tieredCobol, input: tieredInput },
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
