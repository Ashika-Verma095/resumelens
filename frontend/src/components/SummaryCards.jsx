import DonutChart from './DonutChart.jsx'
import ScoreGauge from './ScoreGauge.jsx'

function yearsAndMonths(months) {
  return months == null ? 'Not determined' : `about ${Math.floor(months / 12)} years ${months % 12} months`
}

function ScoreCard({ title, value, note, tone = 'primary', featured = false }) {
  return <article className={`rounded-2xl border p-4 shadow-sm ${featured ? 'border-primary bg-primary text-on-primary' : 'border-line bg-surface text-ink'}`}>
    <p className={`text-xs font-bold uppercase tracking-wide ${featured ? 'text-on-primary/80' : 'text-muted'}`}>{title}</p>
    <div className="mt-3 flex items-center justify-between gap-2">
      {value == null ? <p className="text-2xl font-bold">N/A</p> : <p className="text-3xl font-bold tabular-nums">{value}<span className="ml-0.5 text-base">%</span></p>}
      {value != null && <DonutChart value={value} label={title} size={66} tone={featured ? 'accent' : tone} textTone={featured ? 'on-primary' : 'ink'} />}
    </div>
    {note && <p className={`mt-2 text-xs leading-relaxed ${featured ? 'text-on-primary/85' : 'text-muted-strong'}`}>{note}</p>}
  </article>
}

export default function SummaryCards({ result }) {
  const scores = result.score_breakdown
  const keywordNote = scores.keyword_match == null ? 'No recognizable skills found in the job description.' : 'Catalog skill overlap.'
  return <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-5">
    <article className="rounded-2xl border border-primary bg-primary p-4 shadow-sm"><ScoreGauge score={result.overall_score} featured /></article>
    <ScoreCard title="Keyword match" value={scores.keyword_match} note={keywordNote} tone="accent" />
    <ScoreCard title="Semantic similarity" value={scores.semantic_similarity} note="Resume and role text similarity." />
    <ScoreCard title="Structure quality" value={scores.structure_quality} note="Sections and resume structure." tone="accent" />
    <article className="rounded-2xl border border-line bg-surface-soft p-4"><p className="text-xs font-bold uppercase tracking-wide text-muted">Detected experience</p><p className="mt-4 text-xl font-bold leading-snug text-ink">{yearsAndMonths(result.experience_months_estimate)}</p><p className="mt-2 text-xs text-muted-strong">Estimate from dated experience entries.</p></article>
  </div>
}
