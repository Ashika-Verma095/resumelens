import { beforeEach, describe, expect, it, vi } from 'vitest'
import { fireEvent, render, screen } from '@testing-library/react'
import BuilderPage from './BuilderPage.jsx'

vi.mock('../api.js', () => ({
  extractDraft: vi.fn(), generateResume: vi.fn(), downloadResumePdf: vi.fn(),
}))
import { downloadResumePdf, extractDraft, generateResume } from '../api.js'

const draft = {
  name: null, designation: null, email: null, phone: null, address: null, links: {}, summary: '',
  skills: ['Python'], education: [], experience: [], projects: [],
  missing: [{ id: 'projects', question: 'Any completed projects?', answer: null }],
}
const resume = { ...draft, name: 'Synthetic Candidate', summary: 'A supported summary.', missing: undefined }

beforeEach(() => {
  vi.clearAllMocks()
  vi.stubEnv('VITE_USE_MOCK', 'false')
  extractDraft.mockResolvedValue(draft)
  generateResume.mockResolvedValue({ resume, source: 'rule' })
  downloadResumePdf.mockResolvedValue(undefined)
})

describe('BuilderPage', () => {
  it('shows checklist and includes answers in generation payload', async () => {
    render(<BuilderPage />)
    fireEvent.change(screen.getByLabelText('Job description'), { target: { value: 'A role description '.repeat(8) } })
    fireEvent.click(screen.getByRole('button', { name: 'Analyse Resume' }))
    const answer = await screen.findByLabelText('Any completed projects?')
    fireEvent.change(answer, { target: { value: 'Built a small project.' } })
    fireEvent.click(screen.getByRole('button', { name: 'Generate Tailored Resume' }))
    await screen.findByRole('heading', { name: 'C. Review and edit the result' })
    expect(screen.getAllByLabelText('Name').at(-1)).toHaveValue('Synthetic Candidate')
    expect(generateResume).toHaveBeenCalledWith(expect.objectContaining({ missing: [expect.objectContaining({ answer: 'Built a small project.' })] }), expect.any(String), '', expect.any(AbortSignal))
  })

  it('allows editing generated fields and downloads the edited resume', async () => {
    render(<BuilderPage />)
    fireEvent.change(screen.getByLabelText('Job description'), { target: { value: 'A role description '.repeat(8) } })
    fireEvent.click(screen.getByRole('button', { name: 'Analyse Resume' }))
    fireEvent.click(await screen.findByRole('button', { name: 'Generate Tailored Resume' }))
    await screen.findByRole('heading', { name: 'C. Review and edit the result' })
    expect(screen.getByRole('radio', { name: /^Modern/ })).toBeChecked()
    expect(screen.getByRole('radio', { name: /^Minimal/ })).toBeInTheDocument()
    expect(screen.getByRole('radio', { name: /^Contemporary/ })).toBeInTheDocument()
    fireEvent.click(screen.getByRole('radio', { name: /^Minimal/ }))
    expect(screen.getByRole('radio', { name: /^Minimal/ })).toBeChecked()
    const name = screen.getAllByLabelText('Name').at(-1)
    fireEvent.change(name, { target: { value: 'Edited Name' } })
    fireEvent.click(screen.getByRole('button', { name: 'Download PDF' }))
    expect(downloadResumePdf).toHaveBeenCalledWith(expect.objectContaining({ name: 'Edited Name' }), 'minimal', expect.any(AbortSignal))
  })

  it('shows PDF download errors', async () => {
    downloadResumePdf.mockRejectedValueOnce(new Error('PDF unavailable'))
    render(<BuilderPage />)
    fireEvent.change(screen.getByLabelText('Job description'), { target: { value: 'A role description '.repeat(8) } })
    fireEvent.click(screen.getByRole('button', { name: 'Analyse Resume' }))
    fireEvent.click(await screen.findByRole('button', { name: 'Generate Tailored Resume' }))
    await screen.findByRole('heading', { name: 'C. Review and edit the result' })
    fireEvent.click(screen.getByRole('button', { name: 'Download PDF' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('PDF unavailable')
  })
})
