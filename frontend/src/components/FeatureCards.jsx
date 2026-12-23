import { Link } from 'react-router-dom'
import Icon from './icons.jsx'

const FEATURES = [
  { icon: 'file', title: 'Resume parsing', text: 'Extract readable content from PDF and DOCX files while keeping the upload in memory.' },
  { icon: 'person', title: 'Candidate profile', text: 'Surface detected contact details and role information, with uncertain email readings called out.' },
  { icon: 'layers', title: 'Skills extraction', text: 'Recognize catalog skills in resumes and job descriptions, with unrecognized terms kept separate.' },
  { icon: 'target', title: 'Keyword matching', text: 'See which catalog skills appear in both documents and which role skills are missing from the resume.' },
  { icon: 'chart', title: 'Semantic similarity', text: 'Add a separate text-similarity signal alongside direct keyword matching.' },
  { icon: 'briefcase', title: 'Structure evaluation', text: 'Review section coverage, contact information, dates, bullet usage, and extracted word count.' },
  { icon: 'check', title: 'Skill gap detection', text: 'Distinguish recognized technical skills from other job-description terms that are not scored.' },
  { icon: 'spark', title: 'Actionable suggestions', text: 'Get specific rule-based guidance, with optional AI assistance when enabled by the server.' },
  { icon: 'shield', title: 'In-memory processing', text: 'Uploaded resume files are handled in memory and are not stored by the application.' },
]

export default function FeatureCards() {
  return <section className="px-4 py-10 sm:px-7 sm:py-14">
    <div className="mx-auto max-w-7xl">
      <header className="grid gap-6 border-b border-line pb-7 md:grid-cols-[0.8fr_1.2fr] md:items-end"><div><p className="rl-eyebrow">A closer look</p><h1 className="rl-display mt-3 text-4xl font-medium leading-tight text-ink sm:text-5xl">Useful signals, kept distinct.</h1></div><p className="max-w-2xl text-base leading-7 text-muted-strong">Each part of ResumeLens contributes a different view of the resume and role. The workspace keeps those signals visible so you can judge what matters.</p></header>
      <div className="mt-7 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">{FEATURES.map((feature, index) => <article key={feature.title} className={`rounded-xl border border-line p-5 ${index === 0 || index === 4 || index === 8 ? 'bg-surface-soft' : 'bg-surface'}`}>
        <div className="flex items-start justify-between"><span className="grid h-10 w-10 place-items-center rounded-full border border-line bg-surface text-primary-text"><Icon name={feature.icon} className="h-5 w-5" /></span><span className="font-display text-2xl text-muted/70">0{index + 1}</span></div><h2 className="mt-5 text-lg font-bold text-ink">{feature.title}</h2><p className="mt-2 text-sm leading-relaxed text-muted-strong">{feature.text}</p>
      </article>)}</div>
      <div className="mt-8 flex flex-wrap items-center justify-between gap-4 border-t border-line pt-6"><p className="max-w-2xl text-sm leading-relaxed text-muted-strong">Scores are estimates from this tool’s own analysis; they do not represent the score any real ATS would give.</p><Link to="/analyze" className="rl-primary-button inline-flex min-h-11 items-center gap-2 rounded-full px-5 text-sm font-bold">Try the workspace <Icon name="arrow" className="h-4 w-4" /></Link></div>
    </div>
  </section>
}
