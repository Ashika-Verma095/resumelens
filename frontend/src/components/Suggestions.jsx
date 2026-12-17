const PRIORITIES = [
  ['high', 'High priority', 'bg-priority-high-surface text-priority-high'],
  ['medium', 'Medium priority', 'bg-priority-medium-surface text-priority-medium'],
  ['low', 'Low priority', 'bg-priority-low-surface text-priority-low'],
]

export default function Suggestions({ items }) {
  const aiAssisted = items.some((item) => item.source === 'llm')
  return <section aria-labelledby="suggestions-title">
    <div className="mb-5 flex flex-wrap items-center justify-between gap-3"><div><p className="text-xs font-bold uppercase tracking-wide text-primary-text">Next steps</p><h2 id="suggestions-title" className="mt-1 text-xl font-bold text-ink">Improvement suggestions</h2></div><span className="rounded-full border border-line bg-surface-soft px-3 py-1.5 text-xs font-bold text-ink">{aiAssisted ? 'AI-assisted' : 'Rule-based'}</span></div>
    {items.length === 0 ? <p className="rounded-2xl border border-line bg-surface-soft px-5 py-4 text-sm font-medium text-muted-strong">No specific issues found</p> : <div className="space-y-5">
      {PRIORITIES.map(([priority, title, badgeClass]) => {
        const group = items.filter((item) => item.priority === priority)
        if (!group.length) return null
        return <section key={priority} aria-label={title}><h3 className="mb-2 flex items-center gap-2 text-sm font-bold text-ink"><span className={`rounded-full px-2.5 py-1 text-xs ${badgeClass}`}>{title}</span><span className="text-xs font-medium text-muted">{group.length}</span></h3>
          <ol className="space-y-2">{group.map((item, index) => <li key={`${priority}-${item.category}-${index}`} className="rounded-xl border border-line bg-surface p-4 transition-shadow hover:shadow-sm">
            <div className="mb-2 flex flex-wrap items-center gap-2"><span className={`rounded-full px-2.5 py-1 text-xs font-bold ${badgeClass}`}>{title}</span><span className="text-xs font-semibold capitalize text-muted-strong">{item.category}</span><span className="ml-auto rounded-full border border-line bg-surface-soft px-2 py-0.5 text-xs font-semibold text-muted-strong">{item.source === 'llm' ? 'AI' : 'Rule'}</span></div>
            <p className="text-sm leading-relaxed text-ink">{item.text}</p>
          </li>)}</ol>
        </section>
      })}
    </div>}
  </section>
}
