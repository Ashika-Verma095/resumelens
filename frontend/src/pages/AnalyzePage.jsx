import { Link } from 'react-router-dom'
import UploadForm from '../components/UploadForm.jsx'
import ErrorBanner from '../components/ErrorBanner.jsx'
import LoadingState from '../components/LoadingState.jsx'
import Icon from '../components/icons.jsx'
import CareerPanel from '../components/CareerPanel.jsx'
import { AnalysisDashboard } from './Home.jsx'

const EXPECTATIONS = [
  ['file', 'One resume', 'PDF or DOCX, up to 5 MB'],
  ['briefcase', 'One job description', '100 to 10,000 characters'],
  ['shield', 'In-memory processing', 'Your uploaded file is not stored by this app'],
]

export default function AnalyzePage({ result, error, loading, onSubmit, onCancel, onReset }) {
  return <main>
    <section className="rl-route-hero px-4 py-10 sm:px-7 sm:py-14">
      <div className="mx-auto grid max-w-7xl gap-8 lg:grid-cols-[1fr_auto] lg:items-end">
        <div><p className="rl-eyebrow">Analysis workspace</p><h1 className="rl-display mt-3 max-w-3xl text-4xl font-medium leading-tight tracking-tight text-ink sm:text-5xl">Bring the role and your experience into focus.</h1><p className="mt-4 max-w-2xl text-base leading-7 text-muted-strong">Add a resume and the job description you have in mind. ResumeLens will return a structured view of the fit and the areas to review.</p></div>
        <Link to="/how-it-works" className="inline-flex min-h-11 items-center gap-2 self-start rounded-full border border-control-border bg-surface px-4 text-sm font-semibold text-primary-text hover:bg-surface-soft lg:self-end">How analysis works <Icon name="arrow" className="h-4 w-4" /></Link>
      </div>
    </section>

    <section id="workspace" className="scroll-mt-24 px-4 py-9 sm:px-7 sm:py-12" aria-labelledby="workspace-title">
      <div className="mx-auto max-w-7xl">
        <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_18rem]">
          <div className="rl-workspace-card min-w-0 rounded-2xl border border-line bg-surface p-4 sm:p-7 lg:p-8">
            <div className="mb-6 flex flex-wrap items-end justify-between gap-4"><div><p className="rl-eyebrow">Prepare an analysis</p><h2 id="workspace-title" className="rl-display mt-2 text-3xl font-semibold text-ink">Compare resume and role</h2><p className="mt-2 max-w-2xl text-sm leading-relaxed text-muted-strong">Both inputs are validated in your browser before analysis begins.</p></div><span className="inline-flex items-center gap-2 rounded-full border border-line bg-surface-soft px-3 py-1.5 text-xs font-semibold text-muted-strong"><span className="h-1.5 w-1.5 rounded-full bg-accent" />PDF / DOCX · 5 MB max</span></div>
            <ErrorBanner message={error} />
            {loading && <div className="mb-5"><LoadingState onCancel={onCancel} /></div>}
            <UploadForm onSubmit={onSubmit} loading={loading} />
          </div>
          <aside className="h-fit rounded-2xl border border-line bg-surface-soft p-5 xl:sticky xl:top-24" aria-label="Analysis inputs and privacy">
            <p className="rl-eyebrow">Before you begin</p><h2 className="rl-display mt-2 text-xl font-semibold text-ink">A focused comparison.</h2>
            <ul className="mt-5 space-y-4">{EXPECTATIONS.map(([icon, title, detail]) => <li key={title} className="flex gap-3"><span className="grid h-9 w-9 shrink-0 place-items-center rounded-full bg-surface text-primary-text"><Icon name={icon} className="h-4 w-4" /></span><span><span className="block text-sm font-bold text-ink">{title}</span><span className="mt-0.5 block text-xs leading-relaxed text-muted-strong">{detail}</span></span></li>)}</ul>
            <p className="mt-5 border-t border-line pt-4 text-xs leading-relaxed text-muted-strong">When optional AI suggestions are enabled on the server, redacted resume text may be sent to a third-party AI service.</p>
          </aside>
        </div>
      </div>
    </section>
    {result && <><AnalysisDashboard result={result} onReset={onReset} /><CareerPanel analysisResponse={result} /></>}
  </main>
}
