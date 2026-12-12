import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { useLatestEvaluation } from '../../api/hooks'
import { ErrorState } from '../../components/ErrorState'
import { LoadingState } from '../../components/LoadingState'

export default function ComparePage() {
  const latest = useLatestEvaluation()

  if (latest.isPending) return <LoadingState label="Loading the comparison..." />
  if (latest.isError) return <ErrorState error={latest.error} onRetry={() => void latest.refetch()} />

  const evaluation = latest.data

  if (evaluation.runs.length === 0) {
    return <p className="rounded border border-gray-200 bg-gray-50 p-4 text-gray-700">No runs to compare.</p>
  }

  const chartData = evaluation.runs.map((run) => ({
    name: run.name,
    parity: Number(run.parity_percent),
  }))

  return (
    <div className="space-y-8">
      <h1 className="text-2xl font-semibold">Comparison</h1>

      <div className="overflow-x-auto rounded border border-gray-200">
        <table className="w-full border-collapse text-left text-sm">
          <thead className="bg-gray-50">
            <tr>
              <th className="px-4 py-3 font-medium">Name</th>
              <th className="px-4 py-3 font-medium">Parity %</th>
              <th className="px-4 py-3 font-medium">Failing cases</th>
              <th className="px-4 py-3 font-medium">Time (seconds)</th>
              <th className="px-4 py-3 font-medium">Tokens</th>
              <th className="px-4 py-3 font-medium">Cost (USD)</th>
            </tr>
          </thead>
          <tbody>
            {evaluation.runs.map((run) => (
              <tr key={run.name} className="border-t border-gray-200">
                <td className="px-4 py-3">{run.name}</td>
                <td className="px-4 py-3">{run.parity_percent}%</td>
                <td className="px-4 py-3">{run.failing_cases}</td>
                <td className="px-4 py-3">{run.seconds}</td>
                <td className="px-4 py-3">{run.tokens}</td>
                <td className="px-4 py-3">${run.cost_usd}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <section className="space-y-3">
        <h2 className="text-lg font-semibold">Parity by run</h2>
        <div className="h-72 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={chartData} margin={{ top: 8, right: 24, bottom: 32, left: 16 }}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="name" label={{ value: 'Run', position: 'insideBottom', offset: -20 }} />
              <YAxis
                domain={[0, 100]}
                label={{ value: 'Parity (%)', angle: -90, position: 'insideLeft' }}
              />
              <Tooltip formatter={(value) => [`${value}%`, 'Parity %']} />
              <Bar dataKey="parity" name="Parity %" fill="#2563eb" />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </section>
    </div>
  )
}
