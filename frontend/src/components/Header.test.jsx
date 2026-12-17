import { fireEvent, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import Header from './Header.jsx'

describe('single-page navigation', () => {
  it('links to each page section', () => {
    render(<Header />)
    const nav = screen.getByRole('navigation', { name: 'Main navigation' })
    for (const [label, target] of [['Dashboard', 'dashboard'], ['Analyze Resume', 'workspace'], ['How It Works', 'how-it-works'], ['Features', 'features'], ['About', 'about']]) {
      expect(nav.querySelector(`a[href="#${target}"]`)).toHaveTextContent(label)
    }
  })

  it('opens the mobile menu, closes on Escape, and returns focus to its control', async () => {
    const user = userEvent.setup()
    render(<Header />)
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
    render(<Header />)
    await user.click(screen.getByRole('button', { name: 'Open navigation menu' }))
    await user.click(screen.getByRole('navigation', { name: 'Mobile navigation' }).querySelector('a[href="#features"]'))
    expect(screen.queryByRole('navigation', { name: 'Mobile navigation' })).not.toBeInTheDocument()
  })
})
