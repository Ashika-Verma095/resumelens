import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { MemoryRouter } from 'react-router-dom'
import Header from './components/Header.jsx'
import { ThemeProvider } from './theme.jsx'

afterEach(() => {
  cleanup()
  window.localStorage.clear()
  delete document.documentElement.dataset.theme
  vi.unstubAllGlobals()
})

describe('theme preference', () => {
  it('uses the system preference when no theme is saved', () => {
    vi.stubGlobal('matchMedia', vi.fn(() => ({ matches: true, addEventListener: vi.fn(), removeEventListener: vi.fn() })))
    render(<MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}><ThemeProvider><Header /></ThemeProvider></MemoryRouter>)
    expect(document.documentElement).toHaveAttribute('data-theme', 'dark')
    expect(window.localStorage.getItem('resumelens-theme')).toBeNull()
    expect(screen.getByRole('button', { name: 'Switch to light theme' })).toBeInTheDocument()
  })

  it('persists the explicitly selected theme and restores it on a new mount', () => {
    vi.stubGlobal('matchMedia', vi.fn(() => ({ matches: false, addEventListener: vi.fn(), removeEventListener: vi.fn() })))
    const first = render(<MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}><ThemeProvider><Header /></ThemeProvider></MemoryRouter>)
    fireEvent.click(screen.getByRole('button', { name: 'Switch to dark theme' }))
    expect(document.documentElement).toHaveAttribute('data-theme', 'dark')
    expect(window.localStorage.getItem('resumelens-theme')).toBe('dark')

    first.unmount()
    render(<MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}><ThemeProvider><Header /></ThemeProvider></MemoryRouter>)
    expect(document.documentElement).toHaveAttribute('data-theme', 'dark')
  })
})
