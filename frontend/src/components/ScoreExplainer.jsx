const WEIGHTS = [['Keywords', '40%'], ['Semantic similarity', '40%'], ['Structure', '20%']]

export default function ScoreExplainer({ breakdown, keywordScore }) {
  const pointRows = Object.entries(breakdown).filter(([key]) => key !== 'word_count')
  return <details className="rounded-2xl border border-line bg-surface p-5 shadow-sm"><summary className="cursor-pointer font-bold text-ink">How was this scored?</summary>
    <div className="mt-4 space-y-4 text-sm leading-relaxed text-muted-strong">
      <p>Structure point contributions are shown as reported by the analysis, without inferred maximums.</p>
      {pointRows.length ? <ul className="grid gap-2 sm:grid-cols-2">{pointRows.map(([key, value]) => <li key={key} className="flex justify-between gap-3 rounded-lg bg-surface-soft px-3 py-2"><span className="capitalize">{key.replaceAll('_', ' ')}</span><strong className="text-ink">{value}</strong></li>)}</ul> : <p>No point details reported.</p>}
      <p>Extracted resume word count: <strong className="text-ink">{breakdown.word_count ?? 'Not reported'}</strong></p>
      <p>Score weights: {WEIGHTS.map(([label, value]) => `${label} ${value}`).join(' · ')}.</p>
      {keywordScore == null && <p>When no recognizable job-description skills are found, the remaining score weights are re-normalized to total 100%.</p>}
    </div>
  </details>
}
