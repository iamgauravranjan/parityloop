import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { useNavigate } from 'react-router-dom'
import { useCreateJob } from '../../api/hooks'
import { ErrorState } from '../../components/ErrorState'
import { Icon } from '../../components/icons'
import type { IconName } from '../../components/icons'
import { Spinner } from '../../components/Spinner'
import { Card } from '../../components/ui'
import { buttonClasses, cx } from '../../components/styles'
import { checkRecords, programRecordWidth } from './recordCheck'
import { recordCount, sampleFiles, samples } from './samples'
import type { Sample } from './samples'

const MAX_BYTES = 1_000_000
const COBOL_EXTENSIONS = ['.cob', '.cbl', '.cobol']

function checkCobolFile(file: File): string | null {
  const name = file.name.toLowerCase()
  if (!COBOL_EXTENSIONS.some((ext) => name.endsWith(ext))) {
    return 'The COBOL file must end with .cob, .cbl or .cobol.'
  }
  if (file.size === 0) return 'The COBOL file is empty.'
  if (file.size > MAX_BYTES) return 'The COBOL file is larger than 1 MB.'
  return null
}

function checkInputFile(file: File): string | null {
  if (file.size === 0) return 'The input file is empty.'
  if (file.size > MAX_BYTES) return 'The input file is larger than 1 MB.'
  return null
}

function formatSize(bytes: number): string {
  return bytes < 1024 ? `${bytes} B` : `${(bytes / 1024).toFixed(1)} KB`
}

const pipeline: Array<{ icon: IconName; title: string; text: string }> = [
  { icon: 'search', title: 'Analyze', text: 'Gemini extracts the rules. A scanner finds the COBOL traps and the records that hit them.' },
  { icon: 'code', title: 'Translate', text: 'Gemini writes Python with exact COBOL decimal semantics.' },
  { icon: 'scale', title: 'Compare', text: 'COBOL, Python and Java run every record; each field is compared exactly.' },
  { icon: 'repair', title: 'Repair', text: 'Failures are shrunk to minimal cases and fed back until they match.' },
  { icon: 'user', title: 'Review', text: 'A human accepts, edits or rejects. Edits are re-verified.' },
]

type DropProps = {
  label: string
  hint: string
  icon: IconName
  accept?: string
  file: File | null
  problem: string | null
  note?: string
  onPick: (file: File | null) => void
}

function FileDrop({ label, hint, icon, accept, file, problem, note, onPick }: DropProps) {
  const [over, setOver] = useState(false)
  const ok = file && !problem
  return (
    <div>
      <label
        onDragOver={(e) => {
          e.preventDefault()
          setOver(true)
        }}
        onDragLeave={() => setOver(false)}
        onDrop={(e) => {
          e.preventDefault()
          setOver(false)
          onPick(e.dataTransfer.files?.[0] ?? null)
        }}
        className={cx(
          'group flex cursor-pointer items-center gap-4 rounded-2xl border-2 border-dashed p-5 transition focus-within:ring-2 focus-within:ring-indigo-500 focus-within:ring-offset-2',
          over && 'border-indigo-500 bg-indigo-50',
          !over && ok && 'border-emerald-300 bg-emerald-50/60',
          !over && problem && 'border-rose-300 bg-rose-50/60',
          !over && !file && 'border-slate-300 bg-slate-50 hover:border-indigo-400 hover:bg-indigo-50/40',
        )}
      >
        <span
          className={cx(
            'grid h-12 w-12 shrink-0 place-items-center rounded-xl',
            ok ? 'bg-emerald-500 text-white' : 'bg-white text-indigo-600 shadow-sm ring-1 ring-slate-200',
          )}
        >
          <Icon name={ok ? 'check' : icon} className="h-6 w-6" />
        </span>
        <span className="min-w-0 flex-1">
          <span className="block text-sm font-semibold text-slate-900">{label}</span>
          {file ? (
            <span className="mt-0.5 block truncate font-mono text-xs text-slate-600">
              {file.name} · {formatSize(file.size)}
            </span>
          ) : (
            <span className="mt-0.5 block text-xs text-slate-500">{hint}</span>
          )}
        </span>
        <span className="hidden text-xs font-semibold text-indigo-600 group-hover:underline sm:block">
          {file ? 'Replace' : 'Browse'}
        </span>
        <input
          type="file"
          accept={accept}
          className="sr-only"
          onChange={(e) => onPick(e.target.files?.[0] ?? null)}
        />
      </label>
      {problem ? (
        <p className="mt-2 text-sm text-rose-700">{problem}</p>
      ) : note ? (
        <p className="mt-2 text-sm text-emerald-700">{note}</p>
      ) : null}
    </div>
  )
}

// The file's text once it has been read; undefined while reading or when there is no file.
function useFileText(file: File | null): string | undefined {
  const [read, setRead] = useState<{ file: File; text: string } | null>(null)
  useEffect(() => {
    if (!file || file.size > MAX_BYTES) return
    let current = true
    file.text().then(
      (text) => current && setRead({ file, text }),
      () => undefined, // an unreadable file is reported by the server
    )
    return () => {
      current = false
    }
  }, [file])
  return read && read.file === file ? read.text : undefined
}

export default function UploadPage() {
  const navigate = useNavigate()
  const createJob = useCreateJob()
  const [cobolFile, setCobolFile] = useState<File | null>(null)
  const [inputFile, setInputFile] = useState<File | null>(null)
  const [sampleId, setSampleId] = useState<string | null>(null)

  const cobolProblem = cobolFile ? checkCobolFile(cobolFile) : null
  const cobolText = useFileText(cobolFile)
  const inputText = useFileText(inputFile)
  const inputFileProblem = inputFile ? checkInputFile(inputFile) : null
  const recordCheck =
    inputText !== undefined && !inputFileProblem
      ? checkRecords(inputText, cobolText !== undefined && !cobolProblem ? programRecordWidth(cobolText) : null)
      : null
  const inputProblem = inputFileProblem ?? (recordCheck && !recordCheck.ok ? recordCheck.message : null)
  const canStart =
    Boolean(cobolFile) && Boolean(inputFile) && !cobolProblem && !inputProblem && !createJob.isPending

  function start() {
    if (!cobolFile || !inputFile) return
    createJob.mutate({ cobolFile, inputFile }, { onSuccess: (job) => navigate(`/jobs/${job.job_id}`) })
  }

  function handleSubmit(event: FormEvent) {
    event.preventDefault()
    start()
  }

  function pickCobolFile(file: File | null) {
    createJob.reset()
    setSampleId(null)
    setCobolFile(file)
  }

  function pickInputFile(file: File | null) {
    createJob.reset()
    setSampleId(null)
    setInputFile(file)
  }

  function loadSample(sample: Sample) {
    createJob.reset()
    const files = sampleFiles(sample)
    setCobolFile(files.cobolFile)
    setInputFile(files.inputFile)
    setSampleId(sample.id)
  }

  return (
    <div className="space-y-10">
      <section className="relative overflow-hidden rounded-3xl bg-slate-950 px-8 py-12 text-white shadow-xl sm:px-12">
        <div className="hero-grid absolute inset-0" aria-hidden="true" />
        <div
          className="absolute -right-24 -top-24 h-80 w-80 rounded-full bg-indigo-600/40 blur-3xl"
          aria-hidden="true"
        />
        <div
          className="absolute -bottom-32 left-1/3 h-72 w-72 rounded-full bg-fuchsia-600/25 blur-3xl"
          aria-hidden="true"
        />
        <div className="relative max-w-3xl">
          <span className="inline-flex items-center gap-2 rounded-full border border-white/15 bg-white/5 px-3 py-1 text-xs font-medium text-indigo-200">
            <Icon name="shield" className="h-3.5 w-3.5" />
            Verified AI modernization of legacy code
          </span>
          <p className="mt-5 text-4xl font-extrabold leading-tight tracking-tight sm:text-5xl">
            We know where COBOL hides money bugs.{' '}
            <span className="bg-gradient-to-r from-indigo-300 via-violet-300 to-fuchsia-300 bg-clip-text text-transparent">
              We test those spots first.
            </span>
          </p>
          <p className="mt-4 max-w-2xl text-lg text-slate-300">
            Gemini ports your COBOL to Python and Java. ParityLoop finds the lines where ports lose money, proves
            which records trigger them, and repairs the port until every tested output matches.
          </p>
        </div>
        <ol className="relative mt-10 grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
          {pipeline.map((step, index) => (
            <li key={step.title} className="rounded-2xl border border-white/10 bg-white/5 p-4 backdrop-blur">
              <div className="flex items-center gap-2">
                <span className="grid h-8 w-8 place-items-center rounded-lg bg-indigo-500/20 text-indigo-200">
                  <Icon name={step.icon} className="h-4 w-4" />
                </span>
                <span className="text-xs font-semibold text-slate-400">0{index + 1}</span>
              </div>
              <p className="mt-3 font-semibold">{step.title}</p>
              <p className="mt-1 text-sm leading-snug text-slate-400">{step.text}</p>
            </li>
          ))}
        </ol>
      </section>

      <div className="grid gap-8 lg:grid-cols-[minmax(0,1fr)_360px]">
        <Card className="p-8">
          <h1 className="text-2xl font-bold tracking-tight">Upload a COBOL module</h1>
          <p className="mt-2 text-slate-600">
            Choose the COBOL program and the input records to test it with. ParityLoop ports it to Python and Java,
            runs all three on your test inputs and compares their outputs.
          </p>

          <form onSubmit={handleSubmit} className="mt-6 space-y-4">
            <FileDrop
              label="COBOL file"
              hint=".cob, .cbl or .cobol, up to 1 MB. Drop it here or browse."
              icon="file"
              accept=".cob,.cbl,.cobol"
              file={cobolFile}
              problem={cobolProblem}
              onPick={pickCobolFile}
            />
            <FileDrop
              label="Input records file"
              hint="Any data for this program: one fixed-width record per line, up to 1 MB."
              icon="table"
              file={inputFile}
              problem={inputProblem}
              note={recordCheck?.message}
              onPick={pickInputFile}
            />

            <div className="flex flex-wrap items-center gap-4 pt-2">
              <button type="submit" disabled={!canStart} className={buttonClasses.primary}>
                {createJob.isPending ? <Spinner className="h-4 w-4" /> : <Icon name="spark" className="h-4 w-4" />}
                Start verification
              </button>
              <p className="text-xs text-amber-700">
                Upload only open-source or synthetic code and data. Never confidential client code.
              </p>
            </div>
          </form>

          {createJob.isError ? (
            <div className="mt-6">
              <ErrorState error={createJob.error} onRetry={start} />
            </div>
          ) : null}

          {import.meta.env.DEV && import.meta.env.VITE_USE_MOCKS !== 'false' ? (
            <p className="mt-6 text-xs text-slate-400">
              Mock mode: a COBOL file name containing "bad", "limit", "slow", "fail" or "repair" triggers a
              test case.
            </p>
          ) : null}
        </Card>

        <aside>
          <Card className="p-6">
            <div className="flex items-center gap-2">
              <span className="grid h-8 w-8 place-items-center rounded-lg bg-violet-50 text-violet-600">
                <Icon name="layers" className="h-4 w-4" />
              </span>
              <h2 className="font-semibold">Try a sample</h2>
            </div>
            <p className="mt-2 text-sm text-slate-500">
              Banking programs with made-up data, each with a classic porting trap.
            </p>
            <ul className="mt-4 space-y-2">
              {samples.map((sample) => {
                const active = sample.id === sampleId
                return (
                  <li key={sample.id}>
                    <button
                      type="button"
                      onClick={() => loadSample(sample)}
                      aria-pressed={active}
                      className={cx(
                        'flex w-full items-center gap-3 rounded-xl border px-3 py-2.5 text-left transition',
                        active
                          ? 'border-indigo-400 bg-indigo-50 ring-1 ring-indigo-400'
                          : 'border-slate-200 hover:border-indigo-300 hover:bg-slate-50',
                      )}
                    >
                      <span className="min-w-0 flex-1">
                        <span className="block text-sm font-semibold text-slate-900">{sample.title}</span>
                        <span className="block truncate text-xs text-slate-500">{sample.trap}</span>
                      </span>
                      <span className="shrink-0 rounded-md bg-slate-100 px-1.5 py-0.5 font-mono text-[11px] text-slate-600">
                        {recordCount(sample.input)} rec
                      </span>
                    </button>
                  </li>
                )
              })}
            </ul>
          </Card>
        </aside>
      </div>
    </div>
  )
}
