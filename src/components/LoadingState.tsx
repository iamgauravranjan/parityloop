import { Spinner } from './Spinner'

type Props = { label?: string }

export function LoadingState({ label = 'Loading...' }: Props) {
  return (
    <div className="flex items-center gap-3 rounded-2xl border border-neutral-200 bg-white px-5 py-4 text-neutral-600 shadow-sm">
      <Spinner />
      <span>{label}</span>
    </div>
  )
}
