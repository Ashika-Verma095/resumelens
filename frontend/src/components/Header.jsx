import { useEffect, useRef, useState } from 'react'
import { Link, NavLink } from 'react-router-dom'
import Icon from './icons.jsx'
import { useTheme } from '../theme.jsx'

const NAV_ITEMS = [
  ['/', 'Dashboard', true],
  ['/analyze', 'Analyze Resume'],
  ['/how-it-works', 'How It Works'],
  ['/features', 'Features'],
  ['/organization', 'Organisation'],
  ['/builder', 'Resume Builder'],
  ['/about', 'About'],
]

function ThemeButton() {
  const { theme, setTheme } = useTheme()
  const next = theme === 'dark' ? 'light' : 'dark'
  return <button type="button" onClick={() => setTheme(next)} aria-label={`Switch to ${next} theme`} title={`Switch to ${next} theme`} className="grid min-h-11 min-w-11 place-items-center rounded-full border border-line bg-surface text-ink hover:bg-surface-soft">
    {theme === 'dark'
      ? <svg aria-hidden="true" viewBox="0 0 24 24" className="h-5 w-5" fill="none" stroke="currentColor" strokeWidth="1.7"><circle cx="12" cy="12" r="4" /><path d="M12 2v2m0 16v2M4.93 4.93l1.42 1.42m11.3 11.3 1.42 1.42M2 12h2m16 0h2M4.93 19.07l1.42-1.42m11.3-11.3 1.42-1.42" /></svg>
      : <svg aria-hidden="true" viewBox="0 0 24 24" className="h-5 w-5" fill="none" stroke="currentColor" strokeWidth="1.7"><path d="M20.8 15.2A8.5 8.5 0 0 1 8.8 3.2 8.8 8.8 0 1 0 20.8 15.2Z" /></svg>}
  </button>
}

export default function Header() {
  const [open, setOpen] = useState(false)
  const menuButton = useRef(null)

  useEffect(() => {
    if (!open) return undefined
    function closeOnEscape(event) {
      if (event.key === 'Escape') {
        setOpen(false)
        menuButton.current?.focus()
      }
    }
    window.addEventListener('keydown', closeOnEscape)
    return () => window.removeEventListener('keydown', closeOnEscape)
  }, [open])

  function navigation(mobile = false) {
    return NAV_ITEMS.map(([to, label, end]) => <NavLink key={to} to={to} end={end} onClick={() => mobile && setOpen(false)} className={({ isActive }) => `rounded-full px-3.5 py-2 text-sm font-semibold transition-colors hover:bg-surface-soft focus-visible:ring-2 focus-visible:ring-focus-ring ${isActive ? 'bg-surface-soft text-primary-text' : 'text-muted-strong'}`}>
      {label}
    </NavLink>)
  }

  return <header className="sticky top-0 z-40 border-b border-line bg-page/95 backdrop-blur-md">
    <div className="mx-auto flex max-w-7xl items-center justify-between gap-3 px-4 py-3 sm:px-7">
      <Link to="/" className="flex shrink-0 items-center gap-2.5 rounded-lg text-ink focus-visible:ring-2 focus-visible:ring-focus-ring" aria-label="ResumeLens dashboard">
        <svg aria-hidden="true" viewBox="0 0 40 40" className="h-9 w-9"><rect x="1" y="1" width="38" height="38" rx="12" className="fill-primary" /><path d="M12 10.5h10l6 6v13H12z" fill="none" className="stroke-on-primary" strokeWidth="2" strokeLinejoin="round" /><path d="M22 10.5v6h6M16 22h8m-8 4h6" fill="none" className="stroke-on-primary" strokeWidth="1.8" strokeLinecap="round" /></svg>
        <span className="text-[1.05rem] font-bold tracking-tight">ResumeLens</span>
      </Link>
      <nav aria-label="Main navigation" className="hidden items-center gap-0.5 xl:flex">{navigation()}</nav>
      <div className="ml-auto flex items-center gap-2">
        <ThemeButton />
        <Link to="/analyze" className="rl-primary-button hidden min-h-11 items-center justify-center rounded-full px-4 text-sm font-bold sm:inline-flex">Analyze a resume</Link>
        <button ref={menuButton} type="button" aria-label={open ? 'Close navigation menu' : 'Open navigation menu'} aria-expanded={open} aria-controls="mobile-navigation" onClick={() => setOpen((value) => !value)} className="grid min-h-11 min-w-11 place-items-center rounded-full border border-line bg-surface text-primary-text hover:bg-surface-soft xl:hidden">
          <Icon name={open ? 'close' : 'menu'} className="h-5 w-5" />
        </button>
      </div>
    </div>
    {open && <nav id="mobile-navigation" aria-label="Mobile navigation" className="grid gap-1 border-t border-line bg-page px-4 py-3 sm:px-7 xl:hidden">{navigation(true)}<Link to="/analyze" onClick={() => setOpen(false)} className="rl-primary-button mt-2 inline-flex min-h-11 items-center justify-center rounded-full px-4 text-sm font-bold sm:hidden">Analyze a resume</Link></nav>}
  </header>
}
