import { useParams } from 'react-router-dom'
import type { ReactNode } from 'react'
import type { JavaPort, Job, Parity } from '../../api/schemas'
import CodePanel from '../../components/CodePanel'
import { EmptyState } from '../../components/EmptyState'
import JobGate from '../../components/JobGate'
import { LoadingState } from '../../components/LoadingState'
import { Card, PageHeader, Pill } from '../../components/ui'
import OutputsPanel from '../parity/OutputsPanel'

export default function CodePage() {
  const { jobId } = useParams()
  return <JobGate jobId={jobId}>{(job) => <CodeAndOutputs job={job} />}</JobGate>
}

function CodeAndOutputs({ job }: { job: Job }) {
  return (
    <div className="space-y-8">
      <PageHeader
        eyebrow={`Run ${job.job_id}`}
        title="Code and outputs"
        subtitle="The original COBOL, the Python and Java written from it, and what each program printed for the same input records."
      />

      <CodeCard title="COBOL" status={<Pill>original</Pill>}>
        <CodePanel language="cobol" code={job.cobol_source ?? ''} height="360px" />
      </CodeCard>

      <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
        <CodeCard title="Python" status={<ParityPill parity={job.parity} />}>
          {job.python_code ? (
            <CodePanel language="python" code={job.python_code} height="460px" />
          ) : (
            <EmptyState title="No Python yet" hint="This run has not produced a Python version." />
          )}
        </CodeCard>
        <CodeCard title="Java" status={<JavaStatus java={job.java} />}>
          <JavaCode java={job.java} />
        </CodeCard>
      </div>

      {job.parity ? <OutputsPanel jobId={job.job_id} javaStatus={job.java?.status} /> : null}
    </div>
  )
}

function CodeCard({ title, status, children }: { title: string; status: ReactNode; children: ReactNode }) {
  return (
    <Card className="overflow-hidden">
      <section aria-label={`${title} code`}>
        <div className="flex items-center gap-2 border-b border-neutral-200 px-5 py-3">
          <h2 className="text-base font-semibold">{title}</h2>
          {status}
        </div>
        {children}
      </section>
    </Card>
  )
}

function ParityPill({ parity }: { parity: Parity | undefined }) {
  if (!parity) return null
  return (
    <Pill tone={parity.matched === parity.records ? 'emerald' : 'rose'}>
      {parity.matched} of {parity.records} test inputs matched
    </Pill>
  )
}

function JavaStatus({ java }: { java: JavaPort | undefined }) {
  if (java?.status === 'running') return <Pill tone="amber">in progress</Pill>
  if (java?.status === 'error') return <Pill tone="rose">not finished</Pill>
  return <ParityPill parity={java?.parity} />
}

function JavaCode({ java }: { java: JavaPort | undefined }) {
  if (!java) return <EmptyState title="No Java version" hint="This run was made without a Java version. Start a new run to get one." />
  return (
    <>
      {java.error ? (
        <p role="alert" className="border-b border-rose-200 bg-rose-50 px-5 py-3 text-sm text-rose-800">
          {java.error.error.message}
        </p>
      ) : null}
      {java.java_code ? (
        <CodePanel language="java" code={java.java_code} height="460px" />
      ) : java.status === 'running' ? (
        <LoadingState label="Writing the Java version and checking it against COBOL..." />
      ) : null}
    </>
  )
}
