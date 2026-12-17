import { useEffect, useRef, useState } from 'react'
import Icon from './icons.jsx'

const NAV_ITEMS = [
  ['dashboard', 'Dashboard'],
  ['workspace', 'Analyze Resume'],
  ['how-it-works', 'How It Works'],
  ['features', 'Features'],
  ['about', 'About'],
]

export default function Header() {
  const [active, setActive] = useState('workspace')
  const [open, setOpen] = useState(false)
  const menuButton = useRef(null)

  useEffect(() => {
    if (!('IntersectionObserver' in window)) return undefined
    const observer = new IntersectionObserver((entries) => {
      const visible = entries.filter((entry) => entry.isIntersecting).sort((a, b) => a.boundingClientRect.top - b.boundingClientRect.top)
      if (visible[0]) setActive(visible[0].target.id)
    }, { rootMargin: '-15% 0px -70% 0px' })
    NAV_ITEMS.forEach(([id]) => {
      const target = document.getElementById(id)
      if (target) observer.observe(target)
    })
    return () => observer.disconnect()
  }, [])

  function closeOnEscape(event) {
    if (event.key === 'Escape') {
      setOpen(false)
      menuButton.current?.focus()
    }
  }

  function navigation() {
    return NAV_ITEMS.map(([id, label]) => <a key={id} href={`#${id}`} onClick={() => { setActive(id); setOpen(false) }} aria-current={active === id ? 'location' : undefined}
      className={`rounded-lg px-3 py-2 text-sm font-semibold transition-colors hover:bg-surface-soft focus-visible:ring-2 focus-visible:ring-focus-ring ${active === id ? 'text-primary-text' : 'text-muted-strong'}`}>{label}</a>)
  }

  return <header className="sticky top-0 z-40 border-b border-line bg-surface/95 shadow-sm backdrop-blur-md">
    <div className="mx-auto flex max-w-7xl items-center justify-between gap-4 px-4 py-3 sm:px-7">
      <a href="#top" onClick={() => setActive('workspace')} className="flex shrink-0 items-center gap-2.5 rounded-lg font-bold tracking-tight text-ink focus-visible:ring-2 focus-visible:ring-focus-ring" aria-label="ResumeLens home">
        <svg aria-hidden="true" viewBox="0 0 40 40" className="h-10 w-10"><rect x="1" y="1" width="38" height="38" rx="13" className="fill-primary" /><path d="M12 10.5h10l6 6v13H12z" fill="none" className="stroke-on-primary" strokeWidth="2" strokeLinejoin="round" /><path d="M22 10.5v6h6M16 22h8m-8 4h6" fill="none" className="stroke-on-primary" strokeWidth="1.8" strokeLinecap="round" /></svg>
        <span className="text-lg">ResumeLens</span>
      </a>
      <nav aria-label="Main navigation" className="hidden items-center gap-1 lg:flex">{navigation()}</nav>
      <button ref={menuButton} type="button" aria-label={open ? 'Close navigation menu' : 'Open navigation menu'} aria-expanded={open} aria-controls="mobile-navigation" onClick={() => setOpen((value) => !value)} onKeyDown={closeOnEscape} className="grid h-11 w-11 place-items-center rounded-xl border border-control-border text-primary-text hover:bg-surface-soft lg:hidden">
        <Icon name={open ? 'close' : 'menu'} className="h-6 w-6" />
      </button>
    </div>
    {open && <nav id="mobile-navigation" aria-label="Mobile navigation" className="grid gap-1 border-t border-line bg-surface px-4 py-3 sm:px-7 lg:hidden" onKeyDown={closeOnEscape}>{navigation()}</nav>}
  </header>
}
