import { useParams } from 'react-router-dom'
import type { components } from '../../api/types'
import type { Parity } from '../../api/schemas'
import { EmptyState } from '../../components/EmptyState'
import JobGate from '../../components/JobGate'

export default function ParityPage() {
  const { jobId } = useParams()
  return (
    <JobGate jobId={jobId}>
      {(job) =>
        job.parity ? (
          <ParityReport parity={job.parity} />
        ) : (
          <EmptyState title="No parity report" hint="This run has no comparison results." />
        )
      }
    </JobGate>
  )
}

function ParityReport({ parity }: { parity: Parity }) {
  const allMatched = parity.matched === parity.records
  const percentage =
    parity.records === 0 ? '0.0' : ((parity.matched / parity.records) * 100).toFixed(1)

  return (
    <div className="space-y-6">
      <header className="space-y-3">
        <div>
          <h1 className="text-2xl font-semibold">Parity report</h1>
          <p className="mt-1 text-gray-700">
            {parity.matched} of {parity.records} records matched
            <span className="ml-2 text-sm text-gray-500">({percentage}%)</span>
          </p>
        </div>
        <div
          role="status"
          className={`rounded border px-4 py-3 font-medium ${
            allMatched
              ? 'border-green-200 bg-green-50 text-green-800'
              : 'border-red-200 bg-red-50 text-red-800'
          }`}
        >
          {allMatched ? 'All records matched.' : 'Mismatches found.'}
        </div>
      </header>

      {parity.failures.length === 0 ? (
        <p className="rounded border border-gray-200 bg-gray-50 p-4 text-gray-700">
          No mismatches found
        </p>
      ) : (
        <div className="overflow-x-auto rounded border border-gray-200">
          <table className="w-full border-collapse text-left text-sm">
            <thead className="bg-gray-50">
              <tr>
                <th className="px-4 py-3 font-medium">Record</th>
                <th className="px-4 py-3 font-medium">Field</th>
                <th className="px-4 py-3 font-medium">Expected</th>
                <th className="px-4 py-3 font-medium">Got</th>
                <th className="px-4 py-3 font-medium">Shrunk</th>
              </tr>
            </thead>
            <tbody>
              {parity.failures.map((failure: components['schemas']['Failure']) => (
                <tr
                  key={`${failure.record}-${failure.field}`}
                  className={`border-t border-gray-200 ${
                    failure.shrunk ? 'bg-yellow-50' : 'bg-white'
                  }`}
                >
                  <td className="px-4 py-3">{failure.record}</td>
                  <td className="px-4 py-3">{failure.field}</td>
                  <td className="px-4 py-3 font-mono">{failure.expected}</td>
                  <td className="px-4 py-3 font-mono">{failure.got}</td>
                  <td className="px-4 py-3">
                    {failure.shrunk ? (
                      <span className="rounded bg-yellow-200 px-2 py-1 text-xs font-medium text-yellow-900">
                        Shrunk
                      </span>
                    ) : (
                      'No'
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
