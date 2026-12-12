import { Spinner } from "./Spinner";

type Props = { label?: string };

export function LoadingState({ label = "Loading..." }: Props) {
  return (
    <div className="flex items-center gap-3 p-6 text-gray-600">
      <Spinner />
      <span>{label}</span>
    </div>
  );
}