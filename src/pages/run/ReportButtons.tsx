import { useMutation } from '@tanstack/react-query'
import { getReport } from '../../api/client'
import { ErrorState } from '../../components/ErrorState'
import { Icon } from '../../components/icons'
import { buttonClasses } from '../../components/styles'
import { Card } from '../../components/ui'

function save(blob: Blob, name: string) {
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = name
  link.click()
  setTimeout(() => URL.revokeObjectURL(url), 10_000)
}

export function ReportButtons({ jobId, javaRunning }: { jobId: string; javaRunning: boolean }) {
  const download = useMutation({
    mutationFn: async (format: 'html' | 'json') => save(await getReport(jobId, format), `parityloop-${jobId}.${format}`),
  })
  return (
    <Card className="p-6">
      <section aria-label="Verification report" className="flex flex-wrap items-center justify-between gap-4">
        <div className="min-w-0">
          <h2 className="font-semibold">Verification report</h2>
          <p className="mt-1 text-sm text-neutral-600">
            {javaRunning
              ? 'The Java port is still running. A report downloaded now leaves out its result.'
              : 'Program hash, model, every record, traps, branch coverage, attempts and the review decision.'}
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button type="button" className={buttonClasses.primary} disabled={download.isPending} onClick={() => download.mutate('html')}>
            <Icon name="file" className="h-4 w-4" />
            Printable report
          </button>
          <button type="button" className={buttonClasses.secondary} disabled={download.isPending} onClick={() => download.mutate('json')}>
            <Icon name="code" className="h-4 w-4" />
            JSON
          </button>
        </div>
      </section>
      {download.isError ? (
        <div className="mt-4">
          <ErrorState error={download.error} />
        </div>
      ) : null}
    </Card>
  )
}
