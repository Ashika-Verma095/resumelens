import { Link } from 'react-router-dom'
import Hero from '../components/Hero.jsx'
import EmptyDashboard from '../components/EmptyDashboard.jsx'
import SummaryCards from '../components/SummaryCards.jsx'
import ResultsSidebar from '../components/ResultsSidebar.jsx'
import BreakdownBars from '../components/BreakdownBars.jsx'
import KeywordList from '../components/KeywordList.jsx'
import SkillCoverage from '../components/SkillCoverage.jsx'
import SectionStatus from '../components/SectionStatus.jsx'
import Suggestions from '../components/Suggestions.jsx'
import WarningsBanner from '../components/WarningsBanner.jsx'
import ProfileCard from '../components/ProfileCard.jsx'
import ScoreExplainer from '../components/ScoreExplainer.jsx'
import Icon from '../components/icons.jsx'

const sectionHeading = 'mb-5 flex flex-wrap items-end justify-between gap-3 border-b border-line pb-4'

function dashboardSummary(result) {
  const matched = result.matched_keywords.length
  const missing = result.missing_keywords.length
  const skillsText = result.score_breakdown.keyword_match == null
    ? 'No catalog-recognized skills were detected in the job description.'
    : `${matched} matched and ${missing} missing catalog skills.`
  return `${skillsText} Structure quality: ${result.score_breakdown.structure_quality}%.`
}

export function AnalysisDashboard({ result, onReset }) {
  return <section id="dashboard" className="scroll-mt-24 border-y border-line bg-page px-4 py-12 sm:px-7 sm:py-16" aria-labelledby="dashboard-title">
    <div className="mx-auto max-w-7xl space-y-7">
      <WarningsBanner warnings={result.warnings || []} />
      <section id="dashboard-overview" className="rounded-2xl border border-line bg-surface p-5 shadow-sm sm:p-7">
        <div className="mb-6 flex flex-wrap items-start justify-between gap-4"><div><span className="inline-flex items-center gap-2 rounded-full bg-matched-surface px-3 py-1.5 text-xs font-bold text-matched"><span aria-hidden="true" className="h-2 w-2 rounded-full bg-matched" />Analysis complete</span><h2 id="dashboard-title" className="rl-display mt-3 text-3xl font-semibold tracking-tight text-ink sm:text-4xl">Resume analysis</h2><p className="mt-2 max-w-3xl text-sm leading-relaxed text-muted-strong">{dashboardSummary(result)}</p></div>{onReset ? <button type="button" onClick={onReset} className="inline-flex min-h-11 items-center rounded-full border border-control-border bg-surface px-4 py-2.5 text-sm font-bold text-primary-text hover:bg-surface-soft">Analyze another resume</button> : <Link to="/analyze" className="inline-flex min-h-11 items-center rounded-full border border-control-border bg-surface px-4 py-2.5 text-sm font-bold text-primary-text hover:bg-surface-soft">Analyze another resume</Link>}</div>
        <SummaryCards result={result} />
      </section>
      <div className="grid items-start gap-6 lg:grid-cols-[220px_minmax(0,1fr)] xl:grid-cols-[240px_minmax(0,1fr)]">
        <ResultsSidebar />
        <div className="min-w-0 space-y-6">
          <section id="score-breakdown" className="scroll-mt-24 rounded-2xl border border-line bg-surface p-5 shadow-sm sm:p-7" aria-labelledby="score-breakdown-title">
            <div className={sectionHeading}><div><p className="rl-eyebrow">Score details</p><h2 id="score-breakdown-title" className="rl-display mt-1 text-2xl font-semibold text-ink">How the signals break down</h2></div><p className="text-xs font-semibold text-muted">Each component is scored on a 0–100 scale.</p></div>
            <BreakdownBars scores={result.score_breakdown} />
          </section>

          <section id="skill-analysis" className="scroll-mt-24 rounded-2xl border border-line bg-surface p-5 shadow-sm sm:p-7" aria-labelledby="skill-analysis-title">
            <div className={sectionHeading}><div><p className="rl-eyebrow">Role alignment</p><h2 id="skill-analysis-title" className="rl-display mt-1 text-2xl font-semibold text-ink">Skill analysis</h2></div></div>
            <div className="space-y-6"><SkillCoverage matched={result.matched_keywords} missing={result.missing_keywords} /><KeywordList matched={result.matched_keywords} missing={result.missing_keywords} otherTerms={result.other_terms || []} /></div>
          </section>

          <section id="resume-quality" className="scroll-mt-24 rounded-2xl border border-line bg-surface p-5 shadow-sm sm:p-7" aria-labelledby="resume-quality-title">
            <div className={sectionHeading}><div><p className="rl-eyebrow">Resume structure</p><h2 id="resume-quality-title" className="rl-display mt-1 text-2xl font-semibold text-ink">Resume quality signals</h2></div><p className="text-sm font-semibold text-muted-strong">Word count: {result.structure_breakdown.word_count ?? 'Not reported'}</p></div>
            <SectionStatus found={result.sections_found} missing={result.sections_missing} />
            <div className="mt-6 border-t border-line pt-5"><h3 className="mb-3 text-sm font-bold text-ink">Structure point contributions</h3><p className="mb-3 text-xs text-muted-strong">Values below are reported points; no maximums are inferred.</p><dl className="grid gap-2 sm:grid-cols-2 xl:grid-cols-3">{Object.entries(result.structure_breakdown).filter(([key]) => key !== 'word_count').map(([key, value]) => <div key={key} className="flex items-center justify-between gap-3 rounded-lg bg-surface-soft px-3 py-2.5"><dt className="text-sm capitalize text-muted-strong">{key.replaceAll('_', ' ')}</dt><dd className="font-bold tabular-nums text-ink">{value}</dd></div>)}</dl></div>
            <div className="mt-5 flex flex-wrap items-center gap-2 border-t border-line pt-5"><span className="text-sm font-bold text-ink">Languages found:</span>{result.languages_found.length ? result.languages_found.map((language) => <span key={language} className="rounded-full border border-line bg-surface px-3 py-1 text-xs font-semibold capitalize text-ink">{language}</span>) : <span className="text-sm text-muted">None detected</span>}</div>
          </section>

          <section id="candidate-profile" className="scroll-mt-24 rounded-2xl border border-line bg-surface p-5 shadow-sm sm:p-7"><ProfileCard profile={result.candidate_profile} months={result.experience_months_estimate} languages={result.languages_found} sectionsFound={result.sections_found} sectionsMissing={result.sections_missing} /></section>
          <section id="recommendations" className="scroll-mt-24 rounded-2xl border border-line bg-surface p-5 shadow-sm sm:p-7"><Suggestions items={result.suggestions} /></section>
          <ScoreExplainer breakdown={result.structure_breakdown} keywordScore={result.score_breakdown.keyword_match} />
        </div>
      </div>
    </div>
  </section>
}

function SignalStrip() {
  const signals = [
    ['target', 'Skills against the role', 'Catalog-recognized skills are compared directly.'],
    ['chart', 'Meaning beyond keywords', 'Text similarity adds a separate relevance signal.'],
    ['layers', 'Structure you can inspect', 'See detected sections and resume quality details.'],
  ]
  return <section aria-label="Analysis approach" className="border-b border-line bg-surface px-4 py-8 sm:px-7">
    <div className="mx-auto grid max-w-7xl gap-5 md:grid-cols-3 md:divide-x md:divide-line">{signals.map(([icon, title, text]) => <article key={title} className="flex gap-3 md:px-5 first:md:pl-0 last:md:pr-0"><span className="grid h-10 w-10 shrink-0 place-items-center rounded-full bg-surface-soft text-primary-text"><Icon name={icon} className="h-5 w-5" /></span><div><h2 className="text-sm font-bold text-ink">{title}</h2><p className="mt-1 text-sm leading-relaxed text-muted-strong">{text}</p></div></article>)}</div>
  </section>
}

export default function Home({ result }) {
  return <main>
    <Hero />
    <SignalStrip />
    {result ? <AnalysisDashboard result={result} /> : <section className="px-4 py-8 sm:px-7"><div className="mx-auto max-w-7xl"><EmptyDashboard /></div></section>}
    <section className="px-4 pb-14 sm:px-7"><div className="mx-auto flex max-w-7xl flex-col items-start justify-between gap-5 rounded-2xl bg-primary px-6 py-7 text-on-primary sm:flex-row sm:items-center sm:px-9"><div><p className="text-xs font-extrabold uppercase tracking-[0.15em] text-on-primary/75">A clearer next step</p><h2 className="rl-display mt-2 text-2xl font-semibold sm:text-3xl">Start with the role in front of you.</h2></div><Link to="/analyze" className="inline-flex min-h-12 items-center gap-2 rounded-full bg-surface px-5 font-bold text-primary-text hover:bg-surface-soft">Analyze Resume <Icon name="arrow" className="h-4 w-4" /></Link></div></section>
  </main>
}
