import { useState } from 'react'
import { useOutputs } from '../../api/hooks'
import type { RunOutputs } from '../../api/schemas'
import { ErrorState } from '../../components/ErrorState'
import { Icon } from '../../components/icons'
import { LoadingState } from '../../components/LoadingState'
import { buttonClasses, cx } from '../../components/styles'
import { Card, Pill } from '../../components/ui'
import { filterOutputs, splitLine } from './filterOutputs'

const PAGE_SIZE = 50

export default function OutputsPanel({ jobId }: { jobId: string }) {
  const outputs = useOutputs(jobId)
  return (
    <section aria-label="Program outputs" className="space-y-3">
      <div>
        <h2 className="text-lg font-semibold">Program outputs</h2>
        <p className="mt-1 text-sm text-slate-500">
          What each program printed for every input record. The Python column is the final attempt. Numbers are compared by
          value, so 0004.17 equals 4.17.
        </p>
      </div>
      {outputs.isPending ? (
        <LoadingState label="Loading program outputs..." />
      ) : outputs.isError ? (
        <ErrorState error={outputs.error} onRetry={outputs.error.retryable ? () => void outputs.refetch() : undefined} />
      ) : (
        <OutputsTable outputs={outputs.data} />
      )}
    </section>
  )
}

function OutputLine({ line, diffFields, side }: { line: string | null; diffFields: string[]; side: 'cobol' | 'python' }) {
  if (line === null) return <span className="font-sans italic text-rose-700">no output</span>
  return splitLine(line, diffFields).map((part, index) => (
    <span key={index}>
      {index > 0 ? <span className="text-slate-400">;</span> : null}
      {part.differs ? (
        <mark
          className={cx(
            'rounded px-1 py-0.5 font-semibold',
            side === 'cobol' ? 'bg-emerald-100 text-emerald-900' : 'bg-rose-100 text-rose-900',
          )}
        >
          {part.text}
        </mark>
      ) : (
        part.text
      )}
    </span>
  ))
}

function OutputsTable({ outputs }: { outputs: RunOutputs }) {
  const [search, setSearch] = useState('')
  const [onlyMismatches, setOnlyMismatches] = useState(false)
  const [page, setPage] = useState(1)

  const rows = filterOutputs(outputs.rows, search, onlyMismatches)
  const pages = Math.max(1, Math.ceil(rows.length / PAGE_SIZE))
  const visible = rows.slice((page - 1) * PAGE_SIZE, page * PAGE_SIZE)
  const mismatched = outputs.records - outputs.matched

  return (
    <Card className="overflow-hidden">
      <div className="flex flex-wrap items-center gap-x-5 gap-y-3 border-b border-slate-200 px-5 py-4">
        <div className="flex flex-wrap gap-2">
          <Pill>{outputs.records} records</Pill>
          <Pill tone="emerald">{outputs.matched} match</Pill>
          <Pill tone={mismatched > 0 ? 'rose' : 'slate'}>{mismatched} differ</Pill>
        </div>
        <label className="ml-auto flex items-center gap-2 text-sm font-medium text-slate-700">
          <input
            type="checkbox"
            checked={onlyMismatches}
            onChange={(event) => {
              setOnlyMismatches(event.target.checked)
              setPage(1)
            }}
            className="h-4 w-4 accent-indigo-600"
          />
          Show only mismatches
        </label>
        <input
          type="search"
          aria-label="Search outputs"
          placeholder="Search, or #12 for a record"
          value={search}
          onChange={(event) => {
            setSearch(event.target.value)
            setPage(1)
          }}
          className="w-64 rounded-xl border border-slate-300 px-3 py-2 text-sm"
        />
      </div>

      {outputs.python_error ? (
        <p role="alert" className="border-b border-rose-200 bg-rose-50 px-5 py-3 text-sm text-rose-800">
          The final Python did not finish, so it has no output: <code>{outputs.python_error}</code>
        </p>
      ) : null}

      {rows.length === 0 ? (
        <p className="px-5 py-8 text-center text-sm text-slate-500">
          {onlyMismatches && mismatched === 0 ? 'No mismatches: both programs agree on every record.' : 'No records match this filter.'}
        </p>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full border-collapse text-left text-sm">
            <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
              <tr>
                <th className="px-5 py-3 font-semibold">Record</th>
                <th className="px-5 py-3 font-semibold">Input</th>
                <th className="px-5 py-3 font-semibold">COBOL output</th>
                <th className="px-5 py-3 font-semibold">Python output</th>
                <th className="px-5 py-3 font-semibold">Match</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 font-mono text-xs">
              {visible.map((row) => (
                <tr key={row.record} data-testid="output-row" className={cx('align-top', !row.match && 'bg-rose-50/40')}>
                  <td className="px-5 py-3 text-slate-500">#{row.record}</td>
                  <td className="whitespace-pre px-5 py-3 text-slate-600">{row.input}</td>
                  <td className="min-w-64 whitespace-pre-wrap px-5 py-3">
                    <OutputLine line={row.cobol} diffFields={row.diff_fields} side="cobol" />
                  </td>
                  <td className="min-w-64 whitespace-pre-wrap px-5 py-3">
                    <OutputLine line={row.python} diffFields={row.diff_fields} side="python" />
                  </td>
                  <td className="px-5 py-3">
                    <span
                      role="img"
                      aria-label={row.match ? 'Match' : 'Differs'}
                      className={row.match ? 'text-emerald-600' : 'text-rose-600'}
                    >
                      <Icon name={row.match ? 'check' : 'x'} className="h-4 w-4" strokeWidth={3} />
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {pages > 1 ? (
        <div className="flex items-center justify-between border-t border-slate-200 px-5 py-3 text-sm text-slate-600">
          <span>
            Page {page} of {pages}
          </span>
          <div className="flex gap-2">
            <button type="button" className={buttonClasses.secondary} disabled={page === 1} onClick={() => setPage(page - 1)}>
              Previous
            </button>
            <button type="button" className={buttonClasses.secondary} disabled={page === pages} onClick={() => setPage(page + 1)}>
              Next
            </button>
          </div>
        </div>
      ) : null}
    </Card>
  )
}
