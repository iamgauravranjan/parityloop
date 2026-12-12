type Props = { title: string; hint?: string };

export function EmptyState({ title, hint }: Props) {
  return (
    <div className="rounded-lg border border-dashed border-gray-300 p-8 text-center text-gray-600">
      <p className="font-medium">{title}</p>
      {hint ? <p className="mt-1 text-sm">{hint}</p> : null}
    </div>
  );
}