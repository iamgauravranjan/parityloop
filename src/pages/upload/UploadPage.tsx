import { useState } from 'react'
import type { FormEvent } from 'react'
import { useNavigate } from 'react-router-dom'
import { useCreateJob } from '../../api/hooks'
import { ErrorState } from '../../components/ErrorState'
import { LoadingState } from '../../components/LoadingState'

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

export default function UploadPage() {
  const navigate = useNavigate()
  const createJob = useCreateJob()
  const [cobolFile, setCobolFile] = useState<File | null>(null)
  const [inputFile, setInputFile] = useState<File | null>(null)

  const cobolProblem = cobolFile ? checkCobolFile(cobolFile) : null
  const inputProblem = inputFile ? checkInputFile(inputFile) : null
  const canStart =
    Boolean(cobolFile) &&
    Boolean(inputFile) &&
    !cobolProblem &&
    !inputProblem &&
    !createJob.isPending

  function start() {
    if (!cobolFile || !inputFile) return
    createJob.mutate(
      { cobolFile, inputFile },
      { onSuccess: (job) => navigate(`/jobs/${job.job_id}`) },
    )
  }

  function handleSubmit(event: FormEvent) {
    event.preventDefault()
    start()
  }

  function pickCobolFile(file: File | null) {
    createJob.reset()
    setCobolFile(file)
  }

  function pickInputFile(file: File | null) {
    createJob.reset()
    setInputFile(file)
  }

  return (
    <div className="mx-auto max-w-2xl p-6">
      <h1 className="text-2xl font-semibold">Upload a COBOL module</h1>
      <p className="mt-2 text-gray-600">
        Choose the COBOL program and the input records to test it with. ParityLoop will port
        it to Python, run both on your test inputs and compare their outputs.
      </p>
      <p className="mt-2 text-sm text-amber-700">
        Upload only open-source or synthetic code and data. Never upload confidential or client code.
      </p>

      <form onSubmit={handleSubmit} className="mt-6 space-y-5">
        <div>
          <label htmlFor="cobol-file" className="block text-sm font-medium">
            COBOL file (.cob, .cbl, .cobol)
          </label>
          <input
            id="cobol-file"
            type="file"
            accept=".cob,.cbl,.cobol"
            onChange={(e) => pickCobolFile(e.target.files?.[0] ?? null)}
            className="mt-1 block w-full text-sm"
          />
          {cobolProblem ? <p className="mt-1 text-sm text-red-700">{cobolProblem}</p> : null}
        </div>

        <div>
          <label htmlFor="input-file" className="block text-sm font-medium">
            Input records file
          </label>
          <input
            id="input-file"
            type="file"
            onChange={(e) => pickInputFile(e.target.files?.[0] ?? null)}
            className="mt-1 block w-full text-sm"
          />
          {inputProblem ? <p className="mt-1 text-sm text-red-700">{inputProblem}</p> : null}
        </div>

        <button
          type="submit"
          disabled={!canStart}
          className="rounded bg-gray-900 px-4 py-2 text-white hover:bg-gray-700 disabled:cursor-not-allowed disabled:bg-gray-300"
        >
          Start
        </button>
      </form>

      {createJob.isPending ? <LoadingState label="Starting the run..." /> : null}

      {createJob.isError ? (
        <div className="mt-4">
          <ErrorState error={createJob.error} onRetry={start} />
        </div>
      ) : null}

      {import.meta.env.DEV ? (
        <p className="mt-8 text-xs text-gray-500">
          Mock mode: a COBOL file name containing "bad", "limit", "slow", "fail" or "repair"
          triggers a test case.
        </p>
      ) : null}
    </div>
  )
}
