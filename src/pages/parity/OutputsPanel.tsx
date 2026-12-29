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

export default function OutputsPanel({ jobId, javaStatus }: { jobId: string; javaStatus?: string }) {
  const outputs = useOutputs(jobId, javaStatus)
  return (
    <section aria-label="Program outputs" className="space-y-3">
      <div>
        <h2 className="text-lg font-semibold">Program outputs</h2>
        <p className="mt-1 text-sm text-neutral-500">
          What each program printed for every input record. Python and Java show the final attempt. Numbers are compared by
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

export function OutputLine({ line, diffFields, side }: { line: string | null; diffFields: string[]; side: 'cobol' | 'port' }) {
  if (line === null) return <span className="font-sans italic text-rose-700">no output</span>
  return splitLine(line, diffFields).map((part, index) => (
    <span key={index}>
      {index > 0 ? <span className="text-neutral-400">;</span> : null}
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

function MatchLabel({ match, label }: { match: boolean; label: string }) {
  return (
    <span
      className={cx('flex items-center gap-1.5 self-start font-sans font-semibold', match ? 'text-emerald-700' : 'text-rose-700')}
    >
      {label}
      <span role="img" aria-label={match ? 'matches COBOL' : 'differs from COBOL'}>
        <Icon name={match ? 'check' : 'x'} className="h-3.5 w-3.5" strokeWidth={3} />
      </span>
    </span>
  )
}

export function OutputsTable({ outputs }: { outputs: RunOutputs }) {
  const [search, setSearch] = useState('')
  const [onlyMismatches, setOnlyMismatches] = useState(false)
  const [page, setPage] = useState(1)

  const rows = filterOutputs(outputs.rows, search, onlyMismatches)
  const pages = Math.max(1, Math.ceil(rows.length / PAGE_SIZE))
  const visible = rows.slice((page - 1) * PAGE_SIZE, page * PAGE_SIZE)
  const hasJava = typeof outputs.java_matched === 'number'
  const allAgree = outputs.matched === outputs.records && (!hasJava || outputs.java_matched === outputs.records)

  return (
    <Card className="overflow-hidden">
      <div className="flex flex-wrap items-center gap-x-5 gap-y-3 border-b border-neutral-200 px-5 py-4">
        <div className="flex flex-wrap gap-2">
          <Pill>{outputs.records} records</Pill>
          <Pill tone={outputs.matched === outputs.records ? 'emerald' : 'rose'}>
            Python matches {outputs.matched} of {outputs.records}
          </Pill>
          {hasJava ? (
            <Pill tone={outputs.java_matched === outputs.records ? 'emerald' : 'rose'}>
              Java matches {outputs.java_matched} of {outputs.records}
            </Pill>
          ) : null}
        </div>
        <label className="ml-auto flex items-center gap-2 text-sm font-medium text-neutral-700">
          <input
            type="checkbox"
            checked={onlyMismatches}
            onChange={(event) => {
              setOnlyMismatches(event.target.checked)
              setPage(1)
            }}
            className="h-4 w-4 accent-orange-600"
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
          className="w-64 rounded-xl border border-neutral-300 px-3 py-2 text-sm"
        />
      </div>

      {outputs.python_error ? (
        <p role="alert" className="border-b border-rose-200 bg-rose-50 px-5 py-3 text-sm text-rose-800">
          The final Python did not finish, so it has no output: <code>{outputs.python_error}</code>
        </p>
      ) : null}

      {outputs.java_error ? (
        <p role="alert" className="border-b border-rose-200 bg-rose-50 px-5 py-3 text-sm text-rose-800">
          The final Java did not finish, so it has no output: <code>{outputs.java_error}</code>
        </p>
      ) : null}

      {rows.length === 0 ? (
        <p className="px-5 py-8 text-center text-sm text-neutral-500">
          {onlyMismatches && allAgree ? 'No mismatches: every program agrees on every record.' : 'No records match this filter.'}
        </p>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full border-collapse text-left text-sm">
            <thead className="bg-neutral-50 text-xs uppercase tracking-wide text-neutral-500">
              <tr>
                <th className="px-5 py-3 font-semibold">Record</th>
                <th className="px-5 py-3 font-semibold">{hasJava ? 'Input, then COBOL, Python and Java output' : 'Input, then COBOL and Python output'}</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-neutral-100 font-mono text-xs">
              {visible.map((row) => (
                <tr key={row.record} data-testid="output-row" className={cx('align-top', (!row.match || row.java_match === false) && 'bg-rose-50/40')}>
                  <td className="px-5 py-3 text-neutral-500">#{row.record}</td>
                  <td className="px-5 py-3">
                    <div className="grid grid-cols-[auto_minmax(0,1fr)] gap-x-3 gap-y-1">
                      <span className="font-sans font-semibold text-neutral-500">Input</span>
                      <span className="whitespace-pre-wrap break-all text-neutral-500">{row.input}</span>
                      <span className="font-sans font-semibold text-neutral-500">COBOL</span>
                      <span className="whitespace-pre-wrap" data-testid="cobol-output">
                        <OutputLine
                          line={row.cobol}
                          diffFields={[...row.diff_fields, ...(row.java_diff_fields ?? [])]}
                          side="cobol"
                        />
                      </span>
                      <MatchLabel match={row.match} label="Python" />
                      <span className="whitespace-pre-wrap" data-testid="python-output">
                        <OutputLine line={row.python} diffFields={row.diff_fields} side="port" />
                      </span>
                      {hasJava ? (
                        <>
                          <MatchLabel match={row.java_match === true} label="Java" />
                          <span className="whitespace-pre-wrap" data-testid="java-output">
                            <OutputLine line={row.java ?? null} diffFields={row.java_diff_fields ?? []} side="port" />
                          </span>
                        </>
                      ) : null}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {pages > 1 ? (
        <div className="flex items-center justify-between border-t border-neutral-200 px-5 py-3 text-sm text-neutral-600">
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
