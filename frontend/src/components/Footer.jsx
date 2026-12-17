import Icon from './icons.jsx'

export default function Footer() {
  return <footer className="border-t border-line bg-surface px-4 py-6 sm:px-7"><div className="mx-auto flex max-w-7xl flex-col gap-3 text-xs text-muted sm:flex-row sm:items-center sm:justify-between"><a href="#top" className="inline-flex items-center gap-2 font-bold text-ink"><Icon name="file" className="h-4 w-4 text-primary-text" />ResumeLens</a><p>Resume files are analyzed in memory and not stored by this app. Optional AI suggestions may send redacted resume content to a third-party service.</p><a href="#workspace" className="font-semibold text-primary-text hover:underline">Analyze Resume</a></div></footer>
}
