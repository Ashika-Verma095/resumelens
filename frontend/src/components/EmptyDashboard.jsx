import { Link } from 'react-router-dom'
import Icon from './icons.jsx'

export default function EmptyDashboard() {
  return <section id="dashboard" className="scroll-mt-24 rounded-3xl border border-line bg-surface p-6 shadow-sm sm:p-8" aria-labelledby="dashboard-empty-title">
    <div className="flex flex-col gap-5 sm:flex-row sm:items-center sm:justify-between"><div className="flex items-start gap-4"><span className="grid h-12 w-12 shrink-0 place-items-center rounded-full bg-surface-soft text-primary-text"><Icon name="chart" className="h-6 w-6" /></span><div><p className="rl-eyebrow">Dashboard</p><h2 id="dashboard-empty-title" className="rl-display mt-1 text-2xl font-semibold text-ink">Your analysis will appear here</h2><p className="mt-2 max-w-xl text-sm leading-relaxed text-muted-strong">Upload a resume and add a job description to see the score breakdown, skill comparison, structure review, and suggestions.</p></div></div><Link to="/analyze" className="rl-primary-button inline-flex min-h-11 shrink-0 items-center justify-center gap-2 rounded-full px-4 font-bold">Go to workspace <Icon name="arrow" className="h-4 w-4" /></Link></div>
  </section>
}
