import { fireEvent, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { MemoryRouter } from 'react-router-dom'
import Header from './Header.jsx'
import { ThemeProvider } from '../theme.jsx'

function renderHeader() {
  return render(<MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}><ThemeProvider><Header /></ThemeProvider></MemoryRouter>)
}

describe('site navigation', () => {
  it('links to each dedicated page and indicates the active route', () => {
    renderHeader()
    const nav = screen.getByRole('navigation', { name: 'Main navigation' })
    for (const [label, target] of [['Dashboard', '/'], ['Analyze Resume', '/analyze'], ['How It Works', '/how-it-works'], ['Features', '/features'], ['Organisation', '/organization'], ['About', '/about']]) {
      expect(nav.querySelector(`a[href="${target}"]`)).toHaveTextContent(label)
    }
    expect(nav.querySelector('a[href="/"]')).toHaveAttribute('aria-current', 'page')
    expect(screen.getByRole('button', { name: 'Switch to dark theme' })).toBeInTheDocument()
  })

  it('opens the mobile menu, closes on Escape, and returns focus to its control', async () => {
    const user = userEvent.setup()
    renderHeader()
    const toggle = screen.getByRole('button', { name: 'Open navigation menu' })
    await user.click(toggle)
    expect(toggle).toHaveAttribute('aria-expanded', 'true')
    expect(screen.getByRole('navigation', { name: 'Mobile navigation' })).toBeInTheDocument()
    fireEvent.keyDown(screen.getByRole('navigation', { name: 'Mobile navigation' }), { key: 'Escape' })
    expect(screen.queryByRole('navigation', { name: 'Mobile navigation' })).not.toBeInTheDocument()
    expect(toggle).toHaveAttribute('aria-expanded', 'false')
    expect(toggle).toHaveFocus()
  })

  it('closes the mobile menu after a section link is chosen', async () => {
    const user = userEvent.setup()
    renderHeader()
    await user.click(screen.getByRole('button', { name: 'Open navigation menu' }))
    await user.click(screen.getByRole('navigation', { name: 'Mobile navigation' }).querySelector('a[href="#features"]'))
    expect(screen.queryByRole('navigation', { name: 'Mobile navigation' })).not.toBeInTheDocument()
  })
})
