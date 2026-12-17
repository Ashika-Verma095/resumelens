import DonutChart from './DonutChart.jsx'

export const SCORE_LABELS = Object.freeze({ strong: 75, moderate: 50 })

export function scoreLabel(score) {
  if (score >= SCORE_LABELS.strong) return 'Strong match'
  if (score >= SCORE_LABELS.moderate) return 'Moderate match'
  return 'Weak match'
}

export default function ScoreGauge({ score, featured = false }) {
  return <div className={`flex items-center gap-3 ${featured ? 'text-on-primary' : 'text-ink'}`} aria-label={`${score} out of 100, ${scoreLabel(score)}`}>
    <DonutChart value={score} label="Overall match" size={72} tone={featured ? 'inverse' : 'primary'} textTone={featured ? 'on-primary' : 'ink'} />
    <div><p className={`text-xs font-bold uppercase tracking-wide ${featured ? 'text-on-primary' : 'text-muted'}`}>Overall match</p><p className="mt-1 text-base font-bold">{scoreLabel(score)}</p><p className={`mt-1 text-[0.7rem] leading-relaxed ${featured ? 'text-on-primary' : 'text-muted-strong'}`}>This is an estimate from this tool's own analysis, not the score any real ATS would give.</p></div>
  </div>
}
