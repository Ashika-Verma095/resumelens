const SECTIONS = [
  ['dashboard-overview', 'Overview'],
  ['skill-analysis', 'Skill analysis'],
  ['resume-quality', 'Resume quality'],
  ['candidate-profile', 'Detected profile'],
  ['recommendations', 'Recommendations'],
]

export default function ResultsSidebar() {
  return <nav aria-label="Analysis sections" className="sticky top-24 hidden h-fit rounded-2xl border border-line bg-surface p-3 shadow-sm lg:block">
    <p className="px-3 pb-2 pt-1 text-xs font-bold uppercase tracking-wide text-muted">In this analysis</p>
    <ul className="space-y-1">{SECTIONS.map(([id, label]) => <li key={id}><a href={`#${id}`} className="block rounded-xl px-3 py-2.5 text-sm font-semibold text-muted-strong hover:bg-surface-soft hover:text-primary-text focus-visible:ring-2 focus-visible:ring-focus-ring">{label}</a></li>)}</ul>
  </nav>
}
