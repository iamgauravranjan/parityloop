import { Icon } from './icons'

type Props = { title: string; hint?: string }

export function EmptyState({ title, hint }: Props) {
  return (
    <div className="rounded-2xl border border-dashed border-neutral-300 bg-white p-10 text-center">
      <span className="mx-auto grid h-11 w-11 place-items-center rounded-xl bg-neutral-100 text-neutral-500">
        <Icon name="layers" className="h-5 w-5" />
      </span>
      <p className="mt-3 font-semibold text-neutral-800">{title}</p>
      {hint ? <p className="mt-1 text-sm text-neutral-500">{hint}</p> : null}
    </div>
  )
}
