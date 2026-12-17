import { render, screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import SummaryCards from './SummaryCards.jsx'
import SkillCoverage from './SkillCoverage.jsx'
import Suggestions from './Suggestions.jsx'
import sample from '../mocks/sampleResponse.json'

describe('dashboard summaries', () => {
  it('uses the response values in all five summary cards', () => {
    render(<SummaryCards result={sample} />)
    expect(screen.getByRole('img', { name: `Overall match: ${sample.overall_score} out of 100` })).toBeInTheDocument()
    expect(screen.getByRole('img', { name: `Keyword match: ${sample.score_breakdown.keyword_match} out of 100` })).toBeInTheDocument()
    expect(screen.getByRole('img', { name: `Semantic similarity: ${sample.score_breakdown.semantic_similarity} out of 100` })).toBeInTheDocument()
    expect(screen.getByRole('img', { name: `Structure quality: ${sample.score_breakdown.structure_quality} out of 100` })).toBeInTheDocument()
    expect(screen.getByText(/about \d+ years \d+ months|Not determined/)).toBeInTheDocument()
  })

  it('shows N/A without a ring when keyword score is null', () => {
    const result = structuredClone(sample)
    result.score_breakdown.keyword_match = null
    render(<SummaryCards result={result} />)
    expect(screen.getByText('N/A')).toBeInTheDocument()
    expect(screen.queryByRole('img', { name: /Keyword match:/ })).not.toBeInTheDocument()
    expect(screen.getByText('No recognizable skills found in the job description.')).toBeInTheDocument()
  })

  it('shows an empty state for coverage when both keyword lists are empty', () => {
    render(<SkillCoverage matched={[]} missing={[]} />)
    expect(screen.getByText(/there is no coverage chart/)).toBeInTheDocument()
    expect(screen.queryByRole('progressbar')).not.toBeInTheDocument()
  })

  it('does not count other JD terms as matched skills', () => {
    const result = structuredClone(sample)
    result.other_terms = ['unscored phrase', 'another term']
    render(<>
      <SkillCoverage matched={result.matched_keywords} missing={result.missing_keywords} />
      <p>{result.other_terms.join(', ')}</p>
    </>)
    const chart = screen.getByRole('progressbar', { name: 'Catalog skill coverage' })
    expect(chart).toHaveAttribute('aria-valuemax', String(result.matched_keywords.length + result.missing_keywords.length))
    expect(chart).toHaveAttribute('aria-valuenow', String(result.matched_keywords.length))
  })
})

describe('suggestion priority grouping', () => {
  it('keeps the backend order within each priority and supports zero items', () => {
    const items = [
      { priority: 'low', category: 'content', text: 'Low last', source: 'rule' },
      { priority: 'high', category: 'keywords', text: 'High first', source: 'rule' },
      { priority: 'high', category: 'sections', text: 'High second', source: 'llm' },
      { priority: 'medium', category: 'structure', text: 'Medium middle', source: 'rule' },
    ]
    const { rerender } = render(<Suggestions items={items} />)
    const high = within(screen.getByRole('region', { name: 'High priority' }))
    expect(high.getAllByRole('listitem').map((item) => item.textContent)).toEqual(['High prioritykeywordsRuleHigh first', 'High prioritysectionsAIHigh second'])
    rerender(<Suggestions items={[]} />)
    expect(screen.getByText('No specific issues found')).toBeInTheDocument()
    expect(screen.getByText('Rule-based')).toBeInTheDocument()
  })
})
