export function Logo({ size = 34, withWordmark = false, className = '' }) {
  return (
    <span className={`inline-flex items-center gap-2.5 ${className}`}>
      <svg width={size} height={size} viewBox="0 0 64 64" role="img" aria-label="MunGPT logo">
        <defs>
          <linearGradient id="munLogoGradient" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0" stopColor="#14B8A6" />
            <stop offset="1" stopColor="#2563EB" />
          </linearGradient>
        </defs>
        <rect width="64" height="64" rx="16" style={{ fill: 'var(--logo-bg, #0c1a2e)', stroke: 'var(--border, transparent)' }} strokeWidth="1" />
        <path
          d="M32 9c3 0 5 2 5 5v8h8c3 0 5 2 5 5s-2 5-5 5h-8v8c0 3-2 5-5 5s-5-2-5-5v-8h-8c-3 0-5-2-5-5s2-5 5-5h8v-8c0-3 2-5 5-5z"
          fill="url(#munLogoGradient)"
        />
        <circle cx="32" cy="32" r="3.4" style={{ fill: 'var(--logo-bg, #0c1a2e)' }} />
        <circle cx="14" cy="20" r="2.4" fill="#14B8A6" />
        <circle cx="50" cy="20" r="2.4" fill="#2563EB" />
        <circle cx="14" cy="44" r="2.4" fill="#2563EB" />
        <circle cx="50" cy="44" r="2.4" fill="#14B8A6" />
        <path
          d="M16 21l10 6M48 21l-10 6M16 43l10-6M48 43l-10-6"
          stroke="#94A3B8"
          strokeWidth="1.3"
          opacity=".65"
        />
      </svg>
      {withWordmark && (
        <span className="font-semibold tracking-tight text-[1.02rem]">
          Mun<span className="text-[color:var(--teal)]">GPT</span>
        </span>
      )}
    </span>
  )
}

export function LogoLockup({ size = 34, subtitle }) {
  return (
    <div className="flex items-center gap-2.5">
      <Logo size={size} />
      <div className="leading-tight">
        <div className="font-semibold tracking-tight text-[1.02rem]">
          Mun<span className="text-[color:var(--teal)]">GPT</span>
        </div>
        {subtitle && (
          <div className="hidden sm:block text-[0.62rem] uppercase tracking-[0.18em] text-[color:var(--muted)]">
            {subtitle}
          </div>
        )}
      </div>
    </div>
  )
}

export function LoadingMark({ size = 40, label = 'Loading' }) {
  return (
    <div className="flex flex-col items-center gap-3" role="status" aria-label={label}>
      <div className="relative" style={{ width: size, height: size }}>
        <svg viewBox="0 0 64 64" width={size} height={size} className="absolute inset-0">
          <circle cx="32" cy="32" r="27" fill="none" stroke="var(--border)" strokeWidth="3" />
        </svg>
        <svg viewBox="0 0 64 64" width={size} height={size} className="absolute inset-0 animate-spin" style={{ animationDuration: '1.4s' }}>
          <circle
            cx="32"
            cy="32"
            r="27"
            fill="none"
            stroke="url(#munLogoGradient)"
            strokeWidth="3"
            strokeLinecap="round"
            strokeDasharray="42 140"
          />
        </svg>
        <div className="absolute inset-0 grid place-items-center">
          <div className="h-2 w-2 rounded-full" style={{ background: 'var(--teal)' }} />
        </div>
      </div>
      <span className="text-xs text-[color:var(--muted)]">{label}</span>
    </div>
  )
}
