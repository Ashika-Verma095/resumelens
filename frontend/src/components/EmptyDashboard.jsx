import Icon from './icons.jsx'

export default function EmptyDashboard() {
  return <section id="dashboard" className="scroll-mt-24 rounded-3xl border border-line bg-surface p-6 shadow-sm sm:p-8" aria-labelledby="dashboard-empty-title">
    <div className="flex flex-col gap-5 sm:flex-row sm:items-center sm:justify-between"><div className="flex items-start gap-4"><span className="grid h-12 w-12 shrink-0 place-items-center rounded-2xl bg-primary/10 text-primary-text"><Icon name="chart" className="h-6 w-6" /></span><div><p className="text-xs font-bold uppercase tracking-wide text-muted">Dashboard</p><h2 id="dashboard-empty-title" className="mt-1 text-xl font-bold text-ink">Your analysis will appear here</h2><p className="mt-2 max-w-xl text-sm leading-relaxed text-muted-strong">Upload a resume and add a job description to see the score breakdown, skill comparison, structure review, and suggestions.</p></div></div><a href="#workspace" className="rl-primary-button inline-flex min-h-11 shrink-0 items-center justify-center gap-2 rounded-xl px-4 font-bold">Go to workspace <Icon name="arrow" className="h-4 w-4" /></a></div>
  </section>
}
