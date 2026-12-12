import type { components } from '../../api/types'

export const sampleEvaluation: components['schemas']['Evaluation'] = {
  runs: [
    {
      name: 'One-shot Gemini baseline',
      parity_percent: '97.2',
      failing_cases: 14,
      seconds: 18.4,
      tokens: 820,
      cost_usd: '0.03',
    },
    {
      name: 'ParityLoop',
      parity_percent: '100',
      failing_cases: 0,
      seconds: 32.7,
      tokens: 1450,
      cost_usd: '0.08',
    },
  ],
}
