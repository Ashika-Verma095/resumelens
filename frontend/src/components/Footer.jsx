import { Link } from 'react-router-dom'
import Icon from './icons.jsx'

const FOOTER_LINKS = [
  ['/analyze', 'Analyze Resume'],
  ['/how-it-works', 'How It Works'],
  ['/features', 'Features'],
  ['/organization', 'Organisation'],
  ['/about', 'About'],
]

export default function Footer() {
  return <footer className="border-t border-line bg-surface px-4 py-7 sm:px-7"><div className="mx-auto max-w-7xl">
    <div className="flex flex-col gap-6 lg:flex-row lg:items-start lg:justify-between"><Link to="/" className="inline-flex items-center gap-2 font-bold text-ink"><Icon name="file" className="h-5 w-5 text-primary-text" />ResumeLens</Link><nav aria-label="Footer navigation" className="flex flex-wrap gap-x-5 gap-y-2 text-sm text-muted-strong">{FOOTER_LINKS.map(([to, label]) => <Link key={to} to={to} className="hover:text-primary-text hover:underline">{label}</Link>)}</nav><p className="max-w-md text-xs leading-relaxed text-muted">Resume files are analyzed in memory and not stored by this app. Optional AI suggestions may send redacted resume content to a third-party service.</p></div>
    <div className="mt-6 border-t border-line pt-4 text-xs text-muted">ResumeLens offers an estimate from its own analysis, not a real ATS score.</div>
  </div></footer>
}
