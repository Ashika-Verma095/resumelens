import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import OrganizationPage from './OrganizationPage.jsx'

vi.mock('../api.js', () => ({
  screenResume: vi.fn(),
  downloadOrgReport: vi.fn(),
}))

import { downloadOrgReport, screenResume } from '../api.js'

const longDescription = 'Synthetic engineering role description. '.repeat(4)

function resume(name) {
  return new File(['synthetic file bytes'], name, { type: 'application/pdf', lastModified: 100 })
}

function result(candidate_name, overall_score, keyword_match = 60) {
  return {
    candidate_name, overall_score, keyword_match, semantic_similarity: 70,
    structure_quality: 75, matched_keywords: ['python'], missing_keywords: ['docker'],
    experience_months_estimate: 24, warnings: [],
  }
}

function fillAndChoose(files, shortlistSize = 2) {
  fireEvent.change(screen.getByLabelText('Job title'), { target: { value: 'Software Engineer' } })
  fireEvent.change(screen.getByLabelText('Job description'), { target: { value: longDescription } })
  fireEvent.change(screen.getByLabelText(/Resume files/), { target: { files } })
  fireEvent.change(screen.getByLabelText('Shortlist size'), { target: { value: String(shortlistSize) } })
  fireEvent.click(screen.getByRole('button', { name: 'Screen resumes' }))
}

beforeEach(() => {
  vi.clearAllMocks()
  downloadOrgReport.mockResolvedValue(undefined)
})

afterEach(() => vi.restoreAllMocks())

describe('Organization recruitment page', () => {
  it('continues queue processing after one file fails and supports retry', async () => {
    screenResume.mockRejectedValueOnce(new Error('Synthetic parse failure'))
      .mockResolvedValueOnce(result('Second Candidate', 74))
      .mockResolvedValueOnce(result('First Candidate', 68))
    render(<OrganizationPage />)
    fillAndChoose([resume('one.pdf'), resume('two.pdf')], 1)
    expect(await screen.findByText('Synthetic parse failure')).toBeInTheDocument()
    expect(screen.getByText('Second Candidate')).toBeInTheDocument()
    expect(screenResume).toHaveBeenCalledTimes(2)
    fireEvent.click(screen.getByRole('button', { name: /Retry failed files/ }))
    expect(await screen.findByText('First Candidate')).toBeInTheDocument()
    expect(screenResume).toHaveBeenCalledTimes(3)
  })

  it('preselects the top N by overall score and allows manual changes and sorting', async () => {
    screenResume.mockResolvedValueOnce(result('Alpha', 85, 40))
      .mockResolvedValueOnce(result('Bravo', 74, 95))
      .mockResolvedValueOnce(result('Charlie', 65, 72))
    render(<OrganizationPage />)
    fillAndChoose([resume('a.pdf'), resume('b.pdf'), resume('c.pdf')], 2)
    const table = await screen.findByRole('table')
    expect(await within(table).findByText('Alpha')).toBeInTheDocument()
    await screen.findByRole('checkbox', { name: 'Select Charlie' })
    expect(screen.getByRole('checkbox', { name: 'Select Alpha' })).toBeChecked()
    expect(screen.getByRole('checkbox', { name: 'Select Bravo' })).toBeChecked()
    expect(screen.getByRole('checkbox', { name: 'Select Charlie' })).not.toBeChecked()
    fireEvent.click(screen.getByRole('checkbox', { name: 'Select Alpha' }))
    expect(screen.getByRole('checkbox', { name: 'Select Alpha' })).not.toBeChecked()
    fireEvent.click(within(table).getByRole('button', { name: 'Keyword' }))
    const rows = within(table).getAllByRole('row')
    expect(rows[1]).toHaveTextContent('Bravo')
  })

  it('downloads the recruiter-selected results and reports export errors', async () => {
    screenResume.mockResolvedValue(result('Selected Candidate', 90))
    render(<OrganizationPage />)
    fillAndChoose([resume('selected.pdf')], 1)
    await screen.findByText('Selected Candidate')
    fireEvent.click(screen.getByRole('button', { name: 'Download shortlist PDF' }))
    await waitFor(() => expect(downloadOrgReport).toHaveBeenCalledWith(expect.objectContaining({
      job_title: 'Software Engineer', total_uploaded: 1, total_processed: 1,
      candidates: [expect.objectContaining({ candidate_name: 'Selected Candidate', selected: true, rank: 1 })],
    }), expect.any(AbortSignal)))
    downloadOrgReport.mockRejectedValueOnce(new Error('Synthetic export failure'))
    fireEvent.click(screen.getByRole('button', { name: 'Download shortlist PDF' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Synthetic export failure')
  })

  it('cancels work and resets the in-memory recruitment session', async () => {
    screenResume.mockImplementation((_file, _jd, signal) => new Promise((_resolve, reject) => {
      signal.addEventListener('abort', () => reject(new DOMException('Cancelled', 'AbortError')), { once: true })
    }))
    render(<OrganizationPage />)
    fillAndChoose([resume('waiting.pdf')])
    fireEvent.click(screen.getByRole('button', { name: 'Cancel processing' }))
    await waitFor(() => expect(screen.getByText('waiting.pdf').parentElement).toHaveTextContent('Waiting'))
    fireEvent.click(screen.getByRole('button', { name: 'Reset recruitment session' }))
    expect(screen.queryByRole('region', { name: 'Processing queue' })).not.toBeInTheDocument()
    expect(screen.getByLabelText('Job title')).toHaveValue('')
  })
})
