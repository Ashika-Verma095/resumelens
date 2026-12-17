import Icon from './icons.jsx'

const STEPS = [
  { icon: 'upload', title: 'Upload your resume', text: 'Choose a PDF or DOCX. The file is processed in memory for analysis.' },
  { icon: 'briefcase', title: 'Add the job description', text: 'Paste the role details so the app can compare relevant skills and context.' },
  { icon: 'chart', title: 'Review the analysis', text: 'Explore the score breakdown, skill coverage, detected profile, and recommendations.' },
]

export default function HowItWorks() {
  return <section id="how-it-works" className="scroll-mt-24 border-y border-line bg-page px-4 py-16 sm:px-7 sm:py-20">
    <div className="mx-auto max-w-7xl"><div className="mb-9 flex flex-wrap items-end justify-between gap-4"><div><p className="text-xs font-bold uppercase tracking-[0.16em] text-primary-text">A straightforward workflow</p><h2 className="mt-3 text-3xl font-bold tracking-tight text-ink">From upload to useful next steps</h2></div><a href="#workspace" className="inline-flex items-center gap-2 font-bold text-primary-text hover:underline">Start an analysis <Icon name="arrow" className="h-4 w-4" /></a></div>
      <ol className="grid gap-4 md:grid-cols-3">{STEPS.map((step, index) => <li key={step.title} className="relative rounded-2xl border border-line bg-surface p-6 shadow-sm">
        <div className="mb-5 flex items-center justify-between"><span className="grid h-12 w-12 place-items-center rounded-2xl bg-primary/10 text-primary-text"><Icon name={step.icon} className="h-6 w-6" /></span><span className="text-sm font-bold text-muted">Step {index + 1}</span></div><h3 className="text-lg font-bold text-ink">{step.title}</h3><p className="mt-2 text-sm leading-relaxed text-muted-strong">{step.text}</p>{index < 2 && <div aria-hidden="true" className="absolute -right-3 top-1/2 z-10 hidden h-6 w-6 -translate-y-1/2 place-items-center rounded-full border border-line bg-surface text-primary-text md:grid"><Icon name="arrow" className="h-4 w-4" /></div>}
      </li>)}</ol>
    </div>
  </section>
}
