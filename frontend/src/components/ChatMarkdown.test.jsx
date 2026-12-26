import { describe, expect, it } from 'vitest'
import { render, screen, within } from '@testing-library/react'
import ChatMarkdown from './ChatMarkdown.jsx'

describe('ChatMarkdown', () => {
  it('renders paragraphs and bold text', () => {
    render(<ChatMarkdown>{'A paragraph with **clear emphasis**.'}</ChatMarkdown>)
    expect(screen.getByText('A paragraph with')).toBeInTheDocument()
    expect(screen.getByText('clear emphasis').tagName).toBe('STRONG')
  })

  it('renders bulleted and numbered lists', () => {
    render(<ChatMarkdown>{'- First step\n- Second step\n\n1. First item\n2. Second item'}</ChatMarkdown>)
    expect(screen.getAllByRole('list')).toHaveLength(2)
    expect(screen.getByText('Second step')).toBeInTheDocument()
    expect(screen.getByText('Second item')).toBeInTheDocument()
  })

  it('renders pipe tables semantically and allows horizontal scrolling', () => {
    const { container } = render(<ChatMarkdown>{'| Section | Status |\n|---|---|\n| Skills | Found |'}</ChatMarkdown>)
    const table = screen.getByRole('table')
    expect(within(table).getByRole('columnheader', { name: 'Section' })).toHaveAttribute('scope', 'col')
    expect(within(table).getByRole('cell', { name: 'Found' })).toBeInTheDocument()
    expect(container.querySelector('.overflow-x-auto')).toContainElement(table)
  })

  it('displays injected HTML as harmless text', () => {
    const malicious = '<script>alert(1)</script> <img onerror="alert(2)">'
    render(<ChatMarkdown>{malicious}</ChatMarkdown>)
    expect(screen.getByText(malicious)).toBeInTheDocument()
    expect(document.querySelector('script, img')).toBeNull()
  })

  it('falls back to readable plain text for malformed tables', () => {
    const malformed = '| Section | Status |\n|---|---|\n| Skills | Found | extra |'
    render(<ChatMarkdown>{malformed}</ChatMarkdown>)
    expect(screen.queryByRole('table')).not.toBeInTheDocument()
    expect(document.querySelector('p').textContent).toBe(malformed)
  })
})
