import Header from '../components/Header.jsx'
import Hero from '../components/Hero.jsx'
import UploadForm from '../components/UploadForm.jsx'
import ErrorBanner from '../components/ErrorBanner.jsx'
import LoadingState from '../components/LoadingState.jsx'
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
import HowItWorks from '../components/HowItWorks.jsx'
import FeatureCards from '../components/FeatureCards.jsx'
import ProductInfo from '../components/ProductInfo.jsx'
import About from '../components/About.jsx'
import Footer from '../components/Footer.jsx'

const sectionHeading = 'mb-5 flex flex-wrap items-end justify-between gap-3 border-b border-line pb-4'

function dashboardSummary(result) {
  const matched = result.matched_keywords.length
  const missing = result.missing_keywords.length
  const skillsText = result.score_breakdown.keyword_match == null
    ? 'No catalog-recognized skills were detected in the job description.'
    : `${matched} matched and ${missing} missing catalog skills.`
  return `${skillsText} Structure quality: ${result.score_breakdown.structure_quality}%.`
}

function AnalysisDashboard({ result, onReset }) {
  return <section id="dashboard" className="scroll-mt-24 border-y border-line bg-page px-4 py-12 sm:px-7 sm:py-16" aria-labelledby="dashboard-title">
    <div className="mx-auto max-w-7xl space-y-7">
      <WarningsBanner warnings={result.warnings || []} />
      <section id="dashboard-overview" className="scroll-mt-24 rounded-3xl border border-line bg-surface p-5 shadow-sm sm:p-7">
        <div className="mb-6 flex flex-wrap items-start justify-between gap-4"><div><span className="inline-flex items-center gap-2 rounded-full bg-matched-surface px-3 py-1.5 text-xs font-bold text-matched"><span aria-hidden="true" className="h-2 w-2 rounded-full bg-matched" />Analysis complete</span><h2 id="dashboard-title" className="mt-3 text-2xl font-bold tracking-tight text-ink sm:text-3xl">Resume analysis dashboard</h2><p className="mt-2 max-w-3xl text-sm leading-relaxed text-muted-strong">{dashboardSummary(result)}</p></div><button type="button" onClick={onReset} className="min-h-11 rounded-xl border border-control-border bg-surface px-4 py-2.5 text-sm font-bold text-primary-text hover:bg-surface-soft">Analyze another resume</button></div>
        <SummaryCards result={result} />
      </section>
      <div className="grid items-start gap-6 lg:grid-cols-[220px_minmax(0,1fr)] xl:grid-cols-[240px_minmax(0,1fr)]">
        <ResultsSidebar />
        <div className="min-w-0 space-y-6">
          <section id="score-breakdown" className="scroll-mt-24 rounded-3xl border border-line bg-surface p-5 shadow-sm sm:p-7" aria-labelledby="score-breakdown-title">
            <div className={sectionHeading}><div><p className="text-xs font-bold uppercase tracking-wide text-primary-text">Score details</p><h2 id="score-breakdown-title" className="mt-1 text-xl font-bold text-ink">How the signals break down</h2></div><p className="text-xs font-semibold text-muted">Each component is scored on a 0–100 scale.</p></div>
            <BreakdownBars scores={result.score_breakdown} />
          </section>

          <section id="skill-analysis" className="scroll-mt-24 rounded-3xl border border-line bg-surface p-5 shadow-sm sm:p-7" aria-labelledby="skill-analysis-title">
            <div className={sectionHeading}><div><p className="text-xs font-bold uppercase tracking-wide text-primary-text">Role alignment</p><h2 id="skill-analysis-title" className="mt-1 text-xl font-bold text-ink">Skill analysis</h2></div></div>
            <div className="space-y-6"><SkillCoverage matched={result.matched_keywords} missing={result.missing_keywords} /><KeywordList matched={result.matched_keywords} missing={result.missing_keywords} otherTerms={result.other_terms || []} /></div>
          </section>

          <section id="resume-quality" className="scroll-mt-24 rounded-3xl border border-line bg-surface p-5 shadow-sm sm:p-7" aria-labelledby="resume-quality-title">
            <div className={sectionHeading}><div><p className="text-xs font-bold uppercase tracking-wide text-primary-text">Resume structure</p><h2 id="resume-quality-title" className="mt-1 text-xl font-bold text-ink">Resume quality signals</h2></div><p className="text-sm font-semibold text-muted-strong">Word count: {result.structure_breakdown.word_count ?? 'Not reported'}</p></div>
            <SectionStatus found={result.sections_found} missing={result.sections_missing} />
            <div className="mt-6 border-t border-line pt-5"><h3 className="mb-3 text-sm font-bold text-ink">Structure point contributions</h3><p className="mb-3 text-xs text-muted-strong">Values below are reported points; no maximums are inferred.</p><dl className="grid gap-2 sm:grid-cols-2 xl:grid-cols-3">{Object.entries(result.structure_breakdown).filter(([key]) => key !== 'word_count').map(([key, value]) => <div key={key} className="flex items-center justify-between gap-3 rounded-xl bg-surface-soft px-3 py-2.5"><dt className="text-sm capitalize text-muted-strong">{key.replaceAll('_', ' ')}</dt><dd className="font-bold tabular-nums text-ink">{value}</dd></div>)}</dl></div>
            <div className="mt-5 flex flex-wrap items-center gap-2 border-t border-line pt-5"><span className="text-sm font-bold text-ink">Languages found:</span>{result.languages_found.length ? result.languages_found.map((language) => <span key={language} className="rounded-full border border-line bg-surface px-3 py-1 text-xs font-semibold capitalize text-ink">{language}</span>) : <span className="text-sm text-muted">None detected</span>}</div>
          </section>

          <section id="candidate-profile" className="scroll-mt-24 rounded-3xl border border-line bg-surface p-5 shadow-sm sm:p-7"><ProfileCard profile={result.candidate_profile} months={result.experience_months_estimate} languages={result.languages_found} sectionsFound={result.sections_found} sectionsMissing={result.sections_missing} /></section>

          <section id="recommendations" className="scroll-mt-24 rounded-3xl border border-line bg-surface p-5 shadow-sm sm:p-7"><Suggestions items={result.suggestions} /></section>
          <ScoreExplainer breakdown={result.structure_breakdown} keywordScore={result.score_breakdown.keyword_match} />
        </div>
      </div>
    </div>
  </section>
}

export default function Home({ result, error, loading, onSubmit, onCancel, onReset }) {
  return <div className="min-h-screen bg-page text-ink">
    <Header />
    <Hero />
    <main>
      <section id="workspace" className="scroll-mt-24 bg-page px-4 py-12 sm:px-7 sm:py-16" aria-labelledby="workspace-title">
        <div className="mx-auto max-w-7xl"><div className="mb-6 flex flex-wrap items-end justify-between gap-4"><div><p className="text-xs font-bold uppercase tracking-[0.16em] text-primary-text">Analysis workspace</p><h2 id="workspace-title" className="mt-2 text-2xl font-bold tracking-tight text-ink sm:text-3xl">Compare your resume with a role</h2><p className="mt-2 max-w-2xl text-sm leading-relaxed text-muted-strong">Upload a resume and paste the job description. Both inputs are validated before analysis starts.</p></div><span className="inline-flex items-center gap-2 rounded-full border border-line bg-surface px-3 py-1.5 text-xs font-semibold text-muted-strong">PDF / DOCX <span aria-hidden="true">·</span> 5 MB max</span></div>
          <ErrorBanner message={error} />
          {loading && <div className="mb-5"><LoadingState onCancel={onCancel} /></div>}
            <div className="rl-workspace-card rounded-3xl border border-line bg-surface p-4 sm:p-6 lg:p-8"><UploadForm onSubmit={onSubmit} loading={loading} /></div>
        </div>
      </section>
      {result ? <AnalysisDashboard result={result} onReset={onReset} /> : <div className="mx-auto max-w-7xl px-4 py-4 sm:px-7"><EmptyDashboard /></div>}
      <HowItWorks />
      <FeatureCards />
      <ProductInfo />
      <About />
    </main>
    <Footer />
  </div>
}
