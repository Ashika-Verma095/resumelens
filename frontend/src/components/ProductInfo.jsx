import Icon from './icons.jsx'

const ANALYZES = ['Skills against the supplied job description', 'Semantic similarity between resume and role text', 'Resume section and structure signals', 'Candidate details detected in the resume']
const RECEIVES = ['An overall score and component breakdown', 'Matched and missing catalog-recognized skills', 'Specific resume improvement suggestions', 'Detected profile information and warnings']

function Checklist({ heading, items }) {
  return <div><h3 className="mb-4 text-lg font-bold text-ink">{heading}</h3><ul className="space-y-3">{items.map((item) => <li key={item} className="flex gap-3 text-sm leading-relaxed text-muted-strong"><span className="mt-0.5 grid h-5 w-5 shrink-0 place-items-center rounded-full bg-primary/10 text-primary-text"><Icon name="check" className="h-3.5 w-3.5" /></span>{item}</li>)}</ul></div>
}

export default function ProductInfo() {
  return <section className="bg-surface px-4 py-16 sm:px-7 sm:py-20"><div className="mx-auto grid max-w-7xl gap-8 lg:grid-cols-[0.8fr_1.2fr] lg:items-center">
    <div><p className="text-xs font-bold uppercase tracking-[0.16em] text-primary-text">Understand each signal</p><h2 className="mt-3 text-3xl font-bold tracking-tight text-ink">A review you can inspect, not a black box.</h2><p className="mt-4 leading-relaxed text-muted-strong">ResumeLens brings together skill matching, text similarity, and resume structure. Use each part as a starting point for your own careful review.</p><p className="mt-5 rounded-2xl border-l-4 border-primary bg-page px-4 py-4 text-sm font-semibold leading-relaxed text-ink">“This is an estimate from this tool's own analysis, not the score any real ATS would give.”</p></div>
    <div className="grid gap-6 rounded-3xl border border-line bg-surface-soft p-6 sm:grid-cols-2 sm:p-8"><Checklist heading="What it analyzes" items={ANALYZES} /><Checklist heading="What you receive" items={RECEIVES} /></div>
  </div></section>
}
