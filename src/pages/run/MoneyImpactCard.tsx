import { isOffline } from '../../api/aiModel'
import type { Job } from '../../api/schemas'
import { Icon } from '../../components/icons'
import { Card } from '../../components/ui'
import { rupees } from './rupees'

export function MoneyImpactCard({ job }: { job: Job }) {
  const impact = job.money_impact
  if (!impact) return null
  const none = impact.wrong_records === 0
  const { largest } = impact
  return (
    <Card className="p-6">
      <section aria-label="Money impact" className="flex flex-wrap items-start gap-x-10 gap-y-5">
        <div className="min-w-0">
          <h2 className="flex items-center gap-2 text-sm font-semibold text-neutral-600">
            <Icon name="coin" className="h-4 w-4" />
            If the first Python had shipped
          </h2>
          <p className={none ? 'mt-2 text-4xl font-bold tabular-nums text-emerald-700' : 'mt-2 text-4xl font-bold tabular-nums text-rose-700'}>
            {rupees(impact.total)}
          </p>
          <p className="mt-1 text-sm text-neutral-600">
            {none
              ? `wrong: it already matched all ${impact.records} records.`
              : `wrong across ${impact.wrong_records} of ${impact.records} records, before any repair.`}
          </p>
        </div>
        {none ? null : (
          <div className="min-w-0 flex-1 space-y-2 text-sm text-neutral-700">
            {largest ? (
              <p>
                Largest: record {largest.record}, {largest.field}: COBOL {largest.cobol}, first Python {largest.python}, off by{' '}
                <span className="font-semibold">{rupees(largest.difference)}</span>.
              </p>
            ) : null}
            {impact.unreadable_records > 0 ? (
              <p>{impact.unreadable_records} wrong records have no money amount to compare, so they are not in this total.</p>
            ) : null}
            {impact.fields.length > 0 ? (
              <ul className="flex flex-wrap gap-2">
                {impact.fields.map((field) => (
                  <li key={field.field} className="rounded-lg bg-neutral-100 px-2.5 py-1 font-mono text-xs">
                    {field.field}: {rupees(field.total)} on {field.records}
                  </li>
                ))}
              </ul>
            ) : null}
            <p className="text-xs text-neutral-500">
              Each wrong record counts once, with its largest difference.
              {isOffline(job.model) ? ' Offline practice mode makes its first attempt wrong on purpose, so this is a demo figure.' : ''}
            </p>
          </div>
        )}
      </section>
    </Card>
  )
}
