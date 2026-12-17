/** Render a score ring; null values intentionally have no graphical score. */
export default function DonutChart({ value, label, size = 100, tone = 'primary', textTone = 'ink' }) {
  if (value == null) return null
  const radius = 42
  const circumference = 2 * Math.PI * radius
  const safeValue = Math.max(0, Math.min(100, value))
  const color = tone === 'accent' ? 'var(--rl-accent-graphic)' : tone === 'inverse' ? 'var(--rl-on-primary)' : 'var(--rl-primary)'
  const track = tone === 'inverse' ? 'color-mix(in srgb, var(--rl-on-primary) 58%, var(--rl-primary))' : 'var(--rl-control-border)'
  const textColor = textTone === 'on-primary' ? 'fill-on-primary' : 'fill-ink'
  return <svg width={size} height={size} viewBox="0 0 100 100" role="img" aria-label={`${label}: ${value} out of 100`} className="shrink-0">
    <circle cx="50" cy="50" r={radius} fill="none" stroke={track} strokeWidth="8" />
    <circle cx="50" cy="50" r={radius} fill="none" stroke={color} strokeWidth="8" strokeLinecap="round" strokeDasharray={circumference} strokeDashoffset={circumference * (1 - safeValue / 100)} transform="rotate(-90 50 50)" />
    <text x="50" y="54" textAnchor="middle" dominantBaseline="middle" className={`${textColor} text-[1.2rem] font-bold`}>{value}</text>
  </svg>
}
