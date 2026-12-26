import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import CareerPanel from './CareerPanel.jsx'
import sampleResponse from '../mocks/sampleResponse.json'

vi.mock('../api.js', () => ({
  buildAgentContext: vi.fn((response) => ({
    overall_score: response.overall_score,
    keyword_match: response.score_breakdown?.keyword_match ?? null,
    semantic_similarity: response.score_breakdown?.semantic_similarity ?? null,
    structure_quality: response.score_breakdown?.structure_quality ?? null,
    matched_keywords: response.matched_keywords || [],
    missing_keywords: response.missing_keywords || [],
    other_terms: response.other_terms || [],
    sections_found: response.sections_found || [],
    sections_missing: response.sections_missing || [],
    skill_evidence: response.skill_evidence || {},
    experience_months_estimate: response.experience_months_estimate ?? null,
  })),
  requestRoadmap: vi.fn(),
  downloadRoadmapPdf: vi.fn(),
  sendChat: vi.fn(),
}))

import { buildAgentContext, downloadRoadmapPdf, requestRoadmap, sendChat } from '../api.js'

const roadmap = {
  source: 'rule',
  phases: [{ title: 'Build foundations', weeks_label: 'Weeks 1-4', skills: ['docker'], actions: ['Read documentation.'], deliverables: ['Complete a practice task.'], milestone: 'Review the completed task.', project_idea: 'Build a small synthetic project.' }],
}

beforeEach(() => {
  vi.clearAllMocks()
  requestRoadmap.mockResolvedValue(roadmap)
  downloadRoadmapPdf.mockResolvedValue(undefined)
  sendChat.mockResolvedValue({ answer: 'Synthetic answer', source: 'rule' })
})

afterEach(() => {
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
})

describe('CareerPanel', () => {
  it('stays hidden before analysis exists', () => {
    const { container } = render(<CareerPanel analysisResponse={null} />)
    expect(container).toBeEmptyDOMElement()
  })

  it('generates and renders a roadmap with actions, deliverables, milestone, and project idea', async () => {
    render(<CareerPanel analysisResponse={sampleResponse} />)
    fireEvent.change(screen.getByLabelText('Optional goal'), { target: { value: 'Prepare for a role' } })
    fireEvent.change(screen.getByLabelText('Timeline'), { target: { value: '12' } })
    fireEvent.click(screen.getByRole('button', { name: 'Generate roadmap' }))
    expect(await screen.findByText('Build foundations')).toBeInTheDocument()
    expect(screen.getByText('Rule-based')).toBeInTheDocument()
    expect(screen.getByText('Read documentation.')).toBeInTheDocument()
    expect(screen.getByText('Complete a practice task.')).toBeInTheDocument()
    expect(screen.getByText('Milestone:')).toBeInTheDocument()
    expect(screen.getByText('Review the completed task.')).toBeInTheDocument()
    expect(screen.getByText(/Build a small synthetic project/)).toBeInTheDocument()
    const original = roadmap.phases[0]
    const checkbox = screen.getByRole('checkbox', { name: 'Complete a practice task.' })
    fireEvent.click(checkbox)
    expect(checkbox).toBeChecked()
    expect(original.deliverables).toEqual(['Complete a practice task.'])
    expect(requestRoadmap).toHaveBeenCalledWith(expect.objectContaining({ missing_keywords: ['docker'] }), 'Prepare for a role', 12, expect.any(AbortSignal))
  })

  it('shows roadmap errors and supports cancellation during loading', async () => {
    requestRoadmap.mockRejectedValueOnce(new Error('Roadmap failed'))
    const { rerender } = render(<CareerPanel analysisResponse={sampleResponse} />)
    fireEvent.click(screen.getByRole('button', { name: 'Generate roadmap' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Roadmap failed')

    requestRoadmap.mockImplementationOnce((_context, _goal, _weeks, signal) => new Promise((_resolve, reject) => {
      signal.addEventListener('abort', () => reject(new DOMException('Cancelled', 'AbortError')), { once: true })
    }))
    rerender(<CareerPanel analysisResponse={{ ...sampleResponse, overall_score: 91 }} />)
    fireEvent.click(screen.getByRole('button', { name: 'Generate roadmap' }))
    fireEvent.click(screen.getByRole('button', { name: 'Cancel' }))
    await waitFor(() => expect(screen.queryByText('Building your roadmap…')).not.toBeInTheDocument())
  })

  it('sends chat, displays plain-text answer and source, and clears conversation', async () => {
    render(<CareerPanel analysisResponse={sampleResponse} />)
    fireEvent.click(screen.getByRole('button', { name: 'What should I improve first?' }))
    expect(await screen.findByText('Synthetic answer')).toBeInTheDocument()
    expect(screen.getByText('Rule')).toBeInTheDocument()
    expect(sendChat).toHaveBeenCalledWith(expect.any(Object), 'What should I improve first?', [], null, expect.any(AbortSignal))
    fireEvent.click(screen.getByRole('button', { name: 'Clear conversation' }))
    expect(screen.queryByText('Synthetic answer')).not.toBeInTheDocument()
    expect(screen.getByText('Ask about your score, detected gaps, or a matched skill.')).toBeInTheDocument()
  })

  it('shows chat errors and limits history to eight messages before sending', async () => {
    sendChat.mockRejectedValueOnce(new Error('Chat failed'))
    render(<CareerPanel analysisResponse={sampleResponse} />)
    const chat = screen.getByRole('region', { name: 'Career chat' })
    const form = within(chat).getByLabelText('Your question').closest('form')
    fireEvent.change(within(chat).getByLabelText('Your question'), { target: { value: 'First question' } })
    fireEvent.submit(form)
    expect(await screen.findByRole('alert')).toHaveTextContent('Chat failed')

    for (let index = 0; index < 6; index += 1) {
      fireEvent.change(within(chat).getByLabelText('Your question'), { target: { value: `Question ${index}` } })
      fireEvent.submit(form)
      await waitFor(() => expect(sendChat).toHaveBeenCalledTimes(index + 2))
      await screen.findAllByText('Synthetic answer')
    }
    const lastCall = sendChat.mock.calls.at(-1)
    expect(lastCall[2]).toHaveLength(8)
  })

  it('disables chat sending while a response is pending', async () => {
    let resolveRequest
    sendChat.mockReturnValueOnce(new Promise((resolve) => { resolveRequest = resolve }))
    render(<CareerPanel analysisResponse={sampleResponse} />)
    fireEvent.change(screen.getByLabelText('Your question'), { target: { value: 'A question' } })
    fireEvent.click(screen.getByRole('button', { name: 'Send' }))
    expect(screen.getByRole('button', { name: 'Sending…' })).toBeDisabled()
    resolveRequest({ answer: 'Complete', source: 'llm' })
    expect(await screen.findByText('Complete')).toBeInTheDocument()
    expect(screen.getByText('AI')).toBeInTheDocument()
  })

  it('downloads through the PDF API and removes the JSON download action', async () => {
    render(<CareerPanel analysisResponse={sampleResponse} />)
    fireEvent.click(screen.getByRole('button', { name: 'Generate roadmap' }))
    expect(await screen.findByText('Build foundations')).toBeInTheDocument()
    expect(buildAgentContext).toHaveBeenCalled()
    fireEvent.click(screen.getByRole('button', { name: 'Download PDF' }))
    await waitFor(() => expect(downloadRoadmapPdf).toHaveBeenCalledWith(roadmap, null, expect.any(AbortSignal)))
    expect(screen.queryByRole('button', { name: /JSON/ })).not.toBeInTheDocument()
  })

  it('shows PDF errors without changing the generated roadmap', async () => {
    downloadRoadmapPdf.mockRejectedValueOnce(new Error('PDF service unavailable'))
    render(<CareerPanel analysisResponse={sampleResponse} />)
    fireEvent.click(screen.getByRole('button', { name: 'Generate roadmap' }))
    await screen.findByText('Build foundations')
    fireEvent.click(screen.getByRole('button', { name: 'Download PDF' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('PDF service unavailable')
    expect(screen.getByText('Complete a practice task.')).toBeInTheDocument()
  })
})
