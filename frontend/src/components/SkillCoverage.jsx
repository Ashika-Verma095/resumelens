import Icon from './icons.jsx'

export default function SkillCoverage({ matched, missing }) {
  const total = matched.length + missing.length
  if (!total) return <div className="rl-card-soft p-5"><h3 className="font-bold text-ink">Skill coverage</h3><p className="mt-2 text-sm text-muted-strong">No recognizable catalog skills were detected in the job description, so there is no coverage chart.</p></div>
  const percentage = Math.round((matched.length / total) * 100)
  return <div className="rl-card-soft p-5">
    <div className="flex flex-wrap items-start justify-between gap-4"><div><h3 className="font-bold text-ink">Skill coverage</h3><p className="mt-1 text-sm text-muted-strong">Calculated only from matched and missing keywords returned by the analysis.</p></div><p className="text-2xl font-bold tabular-nums text-ink">{percentage}%</p></div>
    <div className="mt-4 h-3 overflow-hidden rounded-full bg-missing-surface" role="progressbar" aria-label="Catalog skill coverage" aria-valuemin="0" aria-valuemax={total} aria-valuenow={matched.length}>
      <div className="h-full rounded-full bg-matched" style={{ width: `${percentage}%` }} />
    </div>
    <div className="mt-3 flex flex-wrap gap-x-5 gap-y-2 text-sm"><span className="inline-flex items-center gap-2 font-medium text-matched"><Icon name="check" className="h-4 w-4" />Matched: {matched.length}</span><span className="inline-flex items-center gap-2 font-medium text-missing"><span aria-hidden="true" className="font-bold">−</span>Missing: {missing.length}</span><span className="text-muted-strong">Total detected: {total}</span></div>
  </div>
}
