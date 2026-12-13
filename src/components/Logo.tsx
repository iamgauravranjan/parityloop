type Props = { className?: string }

// Two opposing arrows: the same records going through COBOL and Python, and back.
export default function Logo({ className = 'h-8 w-8' }: Props) {
  return (
    <svg viewBox="0 0 32 32" className={className} aria-hidden="true">
      <defs>
        <linearGradient id="parityloop-logo" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#6366f1" />
          <stop offset="1" stopColor="#a855f7" />
        </linearGradient>
      </defs>
      <rect width="32" height="32" rx="8" fill="url(#parityloop-logo)" />
      <path
        d="M8.5 12.5h12l-3-3M23.5 19.5h-12l3 3"
        fill="none"
        stroke="#fff"
        strokeWidth="2.4"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  )
}
