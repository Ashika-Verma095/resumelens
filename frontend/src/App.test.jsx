import { cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { MemoryRouter, useLocation, useNavigate } from 'react-router-dom'
import App from './App.jsx'
import { ThemeProvider } from './theme.jsx'

function RouterProbe() {
  const location = useLocation()
  const navigate = useNavigate()
  return <div><output aria-label="Current route">{location.pathname}</output><button onClick={() => navigate(-1)}>Test browser back</button><button onClick={() => navigate(1)}>Test browser forward</button></div>
}

function renderApp(path = '/') {
  vi.stubGlobal('scrollTo', vi.fn())
  return render(<MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }} initialEntries={[path]}><ThemeProvider><App /><RouterProbe /></ThemeProvider></MemoryRouter>)
}

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

describe('ResumeLens routes', () => {
  it.each([
    ['/', 'See how your experience fits the role.'],
    ['/analyze', 'Bring the role and your experience into focus.'],
    ['/how-it-works', 'A practical review, in five steps.'],
    ['/features', 'Useful signals, kept distinct.'],
    ['/about', 'A more useful first read of your fit.'],
  ])('renders %s directly', (path, heading) => {
    renderApp(path)
    expect(screen.getByRole('heading', { name: heading })).toBeInTheDocument()
    expect(screen.getByRole('navigation', { name: 'Main navigation' })).toBeInTheDocument()
    expect(screen.getByRole('navigation', { name: 'Footer navigation' })).toBeInTheDocument()
  })

  it('navigates without reloading and supports browser back and forward', () => {
    renderApp('/')
    fireEvent.click(within(screen.getByRole('navigation', { name: 'Main navigation' })).getByRole('link', { name: 'Features' }))
    expect(screen.getByLabelText('Current route')).toHaveTextContent('/features')
    expect(screen.getByRole('heading', { name: 'Useful signals, kept distinct.' })).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Test browser back' }))
    expect(screen.getByLabelText('Current route')).toHaveTextContent('/')
    fireEvent.click(screen.getByRole('button', { name: 'Test browser forward' }))
    expect(screen.getByLabelText('Current route')).toHaveTextContent('/features')
  })
})
