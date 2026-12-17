const SCORE_ITEMS = [
  ['keyword_match', 'Keyword match'],
  ['semantic_similarity', 'Semantic similarity'],
  ['structure_quality', 'Structure quality'],
]

export default function BreakdownBars({ scores }) {
  return <div className="space-y-4">
    {SCORE_ITEMS.map(([key, label]) => scores[key] == null
      ? <p key={key} className="text-sm text-muted-strong">{label}: N/A: no recognizable skills found in the job description</p>
      : <div key={key}>
        <div className="mb-1 flex justify-between text-sm"><span className="font-medium text-ink">{label}</span><span className="tabular-nums text-muted">{scores[key]}%</span></div>
        <div role="progressbar" aria-label={label} aria-valuemin="0" aria-valuemax="100" aria-valuenow={scores[key]} className="h-2.5 overflow-hidden rounded-full bg-surface-soft">
          <div className="h-full rounded-full bg-primary" style={{ width: `${scores[key]}%` }} />
        </div>
      </div>)}
  </div>
}
