import { Link } from 'react-router-dom'
import Icon from './icons.jsx'

const STEPS = [
  { icon: 'upload', title: 'Upload your resume', text: 'Choose a PDF or DOCX file. The app extracts its readable text in memory for this analysis.' },
  { icon: 'briefcase', title: 'Add the job description', text: 'Paste the role details so the comparison has the requirements and context you care about.' },
  { icon: 'target', title: 'Review skills and relevance', text: 'Catalog skills are matched directly, while semantic similarity provides a separate text signal.' },
  { icon: 'layers', title: 'Inspect the resume structure', text: 'See detected sections, profile details, dates, languages, and the word count used in the analysis.' },
  { icon: 'chart', title: 'Choose what to improve', text: 'Review the match summary and specific suggestions, then decide what reflects your real experience.' },
]

export default function HowItWorks() {
  return <section className="px-4 py-10 sm:px-7 sm:py-14">
    <div className="mx-auto max-w-7xl">
      <div className="rl-route-hero rounded-2xl border border-line px-6 py-8 sm:px-9 sm:py-10"><p className="rl-eyebrow">How it works</p><h1 className="rl-display mt-3 max-w-3xl text-4xl font-medium leading-tight text-ink sm:text-5xl">A practical review, in five steps.</h1><p className="mt-4 max-w-2xl text-base leading-7 text-muted-strong">ResumeLens turns a resume and a job description into a set of signals you can inspect and use in your own judgment.</p></div>
      <ol className="relative mt-8 grid gap-4 md:grid-cols-2 xl:grid-cols-5">{STEPS.map((step, index) => <li key={step.title} className="relative rounded-xl border border-line bg-surface p-5 shadow-sm">
        <div className="mb-5 flex items-center justify-between"><span className="grid h-11 w-11 place-items-center rounded-full bg-surface-soft text-primary-text"><Icon name={step.icon} className="h-5 w-5" /></span><span className="font-display text-3xl text-primary/70">0{index + 1}</span></div><h2 className="text-base font-bold text-ink">{step.title}</h2><p className="mt-2 text-sm leading-relaxed text-muted-strong">{step.text}</p>
      </li>)}</ol>
      <div className="mt-8 flex flex-col items-start justify-between gap-5 rounded-xl border border-line bg-surface-soft p-6 sm:flex-row sm:items-center sm:px-8"><div><p className="rl-eyebrow">Ready when you are</p><h2 className="rl-display mt-2 text-2xl font-semibold text-ink">Start with one role you’re considering.</h2></div><Link to="/analyze" className="rl-primary-button inline-flex min-h-12 items-center gap-2 rounded-full px-5 font-bold">Analyze Resume <Icon name="arrow" className="h-4 w-4" /></Link></div>
    </div>
  </section>
}
