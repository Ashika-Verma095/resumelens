import { render, screen, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import Home from './Home.jsx'
import sample from '../mocks/sampleResponse.json'

describe('analysis results', () => {
  it('renders score, all score bars, keyword groups, suggestions, profile, and warnings', () => {
    render(<MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}><Home result={sample} /></MemoryRouter>)
    expect(screen.getByText(`${sample.overall_score}`)).toBeInTheDocument()
    expect(screen.getByRole('progressbar', { name: 'Keyword match' })).toHaveAttribute('aria-valuenow', String(sample.score_breakdown.keyword_match))
    expect(screen.getByRole('progressbar', { name: 'Semantic similarity' })).toBeInTheDocument()
    expect(screen.getByRole('progressbar', { name: 'Structure quality' })).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'Other terms in the job description (not scored)' })).toBeInTheDocument()
    expect(screen.getByText('Matched keywords')).toBeInTheDocument()
    expect(screen.getByText('Missing keywords')).toBeInTheDocument()
    expect(screen.getByText('Improvement suggestions')).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'Detected profile' })).toBeInTheDocument()
    if (sample.suggestions.length) {
      const suggestionSection = screen.getByRole('heading', { name: 'Improvement suggestions' }).closest('section')
      expect(within(suggestionSection).getAllByText(sample.suggestions[0].source === 'llm' ? 'AI' : 'Rule').length).toBeGreaterThan(0)
    }
    if (sample.warnings.length) expect(screen.getByLabelText('Analysis warnings')).toBeInTheDocument()
    expect(screen.getByText('How was this scored?')).toBeInTheDocument()
  })

  it('handles null scores and profile fields, empty lists, and low confidence', () => {
    const edge = structuredClone(sample)
    edge.score_breakdown.keyword_match = null
    edge.suggestions = []
    edge.warnings = []
    edge.matched_keywords = []
    edge.missing_keywords = []
    edge.other_terms = []
    edge.candidate_profile = { name: null, designation: null, email: 'person@sample.test', email_confidence: 'low', phone: null, address: null, links: {} }
    edge.experience_months_estimate = null
    edge.languages_found = []
    edge.sections_found = []
    edge.sections_missing = []
    render(<MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}><Home result={edge} /></MemoryRouter>)
    expect(screen.getByText('Keyword match: N/A: no recognizable skills found in the job description')).toBeInTheDocument()
    expect(screen.queryByRole('progressbar', { name: 'Keyword match' })).not.toBeInTheDocument()
    expect(screen.getAllByText('None detected').length).toBeGreaterThan(0)
    expect(screen.getByText('No specific issues found')).toBeInTheDocument()
    expect(screen.getByText('Rule-based')).toBeInTheDocument()
    expect(screen.getAllByText('Not determined').length).toBeGreaterThan(0)
    expect(screen.getByText('This email may be misread. Please check it.')).toBeInTheDocument()
    expect(screen.getAllByText('Not detected').length).toBeGreaterThan(0)
  })
})
