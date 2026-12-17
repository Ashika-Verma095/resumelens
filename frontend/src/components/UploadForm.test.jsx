import { fireEvent, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import UploadForm from './UploadForm.jsx'

const VALID_JD = 'Seeking a software engineer to build, test, and maintain reliable applications. '.repeat(2)

describe('UploadForm validation', () => {
  it('rejects a file type outside PDF and DOCX', async () => {
    const user = userEvent.setup()
    render(<UploadForm onSubmit={vi.fn()} loading={false} onCancel={vi.fn()} />)
    fireEvent.change(screen.getByLabelText('Resume file'), { target: { files: [new File(['sample'], 'resume.txt', { type: 'text/plain' })] } })
    expect(screen.getByText('Only PDF and DOCX files are supported.')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Analyze resume' })).toBeDisabled()
  })

  it('rejects files over 5 MB', async () => {
    const user = userEvent.setup()
    render(<UploadForm onSubmit={vi.fn()} loading={false} onCancel={vi.fn()} />)
    const large = new File([new Uint8Array(5 * 1024 * 1024 + 1)], 'large.pdf', { type: 'application/pdf' })
    await user.upload(screen.getByLabelText('Resume file'), large)
    expect(screen.getByText('The resume must be 5 MB or smaller.')).toBeInTheDocument()
  })

  it('rejects a JD shorter than 100 characters and enables submission when valid', async () => {
    const user = userEvent.setup()
    const onSubmit = vi.fn()
    render(<UploadForm onSubmit={onSubmit} loading={false} onCancel={vi.fn()} />)
    const button = screen.getByRole('button', { name: 'Analyze resume' })
    expect(screen.getByText('Enter at least 100 characters.')).toBeInTheDocument()
    await user.upload(screen.getByLabelText('Resume file'), new File(['synthetic'], 'resume.pdf', { type: 'application/pdf' }))
    await user.type(screen.getByLabelText('Job description'), VALID_JD)
    expect(button).toBeEnabled()
    await user.click(button)
    expect(onSubmit).toHaveBeenCalledOnce()
  })

  it('rejects a JD longer than 10,000 characters', () => {
    render(<UploadForm onSubmit={vi.fn()} loading={false} onCancel={vi.fn()} />)
    fireEvent.change(screen.getByLabelText('Job description'), { target: { value: 'x'.repeat(10_001) } })
    expect(screen.getByText('Use 10,000 characters or fewer.')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Analyze resume' })).toBeDisabled()
  })

  it('disables analysis while loading', () => {
    render(<UploadForm onSubmit={vi.fn()} loading onCancel={vi.fn()} />)
    expect(screen.getByRole('button', { name: 'Analyzing…' })).toBeDisabled()
  })
})
