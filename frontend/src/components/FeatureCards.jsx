import Icon from './icons.jsx'

const FEATURES = [
  { icon: 'spark', title: 'AI-powered resume analysis', text: 'Review the resume as extracted by the app and see evidence-backed signals that shape the analysis.' },
  { icon: 'target', title: 'Job description matching', text: 'Compare catalog-recognized skills and semantic relevance against the role you provide.' },
  { icon: 'check', title: 'Skill gap detection', text: 'See matched and missing skills separately, with unscored job-description terms kept distinct.' },
  { icon: 'layers', title: 'Resume structure analysis', text: 'Inspect detected sections, contact details, dates, bullets, and the extracted word count.' },
  { icon: 'chart', title: 'Actionable recommendations', text: 'Get specific rule-based guidance, with optional AI assistance when the server is configured for it.' },
  { icon: 'person', title: 'Candidate profile extraction', text: 'Review detected contact and profile details, with low-confidence email extraction clearly flagged.' },
]

export default function FeatureCards() {
  return <section id="features" className="scroll-mt-24 bg-surface px-4 py-16 sm:px-7 sm:py-20">
    <div className="mx-auto max-w-7xl"><div className="mb-8 max-w-2xl"><p className="text-xs font-bold uppercase tracking-[0.16em] text-primary-text">Built for a clearer review</p><h2 className="mt-3 text-3xl font-bold tracking-tight text-ink">A closer look at the resume-to-role fit</h2><p className="mt-3 leading-relaxed text-muted-strong">ResumeLens combines several understandable signals in one place, so you can inspect what the analysis found.</p></div>
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">{FEATURES.map((feature, index) => <article key={feature.title} className={`rounded-2xl border border-line p-5 transition-shadow hover:shadow-md ${index === 0 || index === 5 ? 'bg-surface-soft' : 'bg-surface'}`}>
        <span className="mb-5 grid h-11 w-11 place-items-center rounded-xl bg-primary/10 text-primary-text"><Icon name={feature.icon} className="h-6 w-6" /></span><h3 className="text-lg font-bold text-ink">{feature.title}</h3><p className="mt-2 text-sm leading-relaxed text-muted-strong">{feature.text}</p>
      </article>)}</div>
    </div>
  </section>
}
