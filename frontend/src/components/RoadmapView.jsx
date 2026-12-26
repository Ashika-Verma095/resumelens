import { useEffect, useState } from 'react'

function SourceBadge({ source }) {
  return <span className="rounded-full border border-line bg-surface-soft px-3 py-1.5 text-xs font-bold text-ink">
    {source === 'llm' ? 'AI-assisted' : 'Rule-based'}
  </span>
}

export default function RoadmapView({ roadmap, loading, error, downloadError, downloadLoading, onCancel, onCancelDownload, onDownload }) {
  const [completed, setCompleted] = useState({})

  useEffect(() => setCompleted({}), [roadmap])

  if (loading) return <div className="rounded-2xl border border-line bg-surface-soft p-5" aria-live="polite">
    <p className="font-semibold text-ink">Building your roadmap…</p>
    <button type="button" onClick={onCancel} className="mt-3 min-h-11 rounded-xl border border-control-border bg-surface px-4 text-sm font-semibold text-primary-text focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary">Cancel</button>
  </div>

  if (error) return <p role="alert" className="rounded-xl border border-warning-line bg-warning-surface p-4 text-sm font-semibold text-warning">{error}</p>
  if (!roadmap) return <p className="rounded-xl border border-line bg-surface-soft p-4 text-sm text-muted-strong">Your roadmap will appear here.</p>

  const phases = Array.isArray(roadmap.phases) ? roadmap.phases : []
  return <section className="space-y-4" aria-label="Career roadmap">
    <div className="flex flex-wrap items-center justify-between gap-3">
      <SourceBadge source={roadmap.source} />
      <button type="button" disabled={downloadLoading || phases.length === 0} onClick={onDownload} className="min-h-11 rounded-xl border border-control-border bg-surface px-4 text-sm font-semibold text-primary-text hover:bg-surface-soft disabled:cursor-not-allowed disabled:opacity-50 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary">{downloadLoading ? 'Preparing PDF…' : 'Download PDF'}</button>
    </div>
    {downloadLoading && <div className="rounded-xl border border-line bg-surface-soft p-3 text-sm text-muted-strong" aria-live="polite">Preparing your roadmap PDF… <button type="button" onClick={onCancelDownload} className="ml-2 min-h-9 rounded-lg px-2 font-semibold text-primary-text underline focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary">Cancel</button></div>}
    {downloadError && <p role="alert" className="rounded-xl border border-warning-line bg-warning-surface p-3 text-sm font-semibold text-warning">{downloadError}</p>}
    {phases.length === 0 ? <p className="rounded-xl border border-line bg-surface-soft p-4 text-sm text-muted-strong">No roadmap phases were returned. Try generating it again.</p> : phases.map((phase, index) => <article key={`${phase.title}-${index}`} className="rounded-2xl border border-line bg-surface p-4 sm:p-5">
      <div className="flex flex-wrap items-start justify-between gap-2"><h3 className="text-base font-bold text-ink">{phase.title}</h3><span className="rounded-full bg-surface-soft px-3 py-1 text-xs font-semibold text-muted-strong">{phase.weeks_label}</span></div>
      {phase.skills?.length > 0 && <ul aria-label={`${phase.title} skills`} className="mt-3 flex flex-wrap gap-2">{phase.skills.map((skill) => <li key={skill} className="rounded-full border border-line bg-surface-soft px-3 py-1 text-xs font-semibold text-ink">{skill}</li>)}</ul>}
      {phase.actions?.length > 0 && <ul className="mt-4 list-disc space-y-2 pl-5 text-sm leading-relaxed text-muted-strong">{phase.actions.map((action, actionIndex) => <li key={`${action}-${actionIndex}`}>{action}</li>)}</ul>}
      {phase.deliverables?.length > 0 && <fieldset className="mt-4 border-t border-line pt-3"><legend className="px-1 text-sm font-bold text-ink">Deliverables</legend><ul className="mt-2 space-y-2">{phase.deliverables.map((deliverable, deliverableIndex) => {
        const key = `${index}-${deliverableIndex}`
        return <li key={key}><label className="flex cursor-pointer items-start gap-3 rounded-lg px-2 py-2 text-sm leading-relaxed text-muted-strong hover:bg-surface-soft"><input type="checkbox" checked={Boolean(completed[key])} onChange={(event) => setCompleted((current) => ({ ...current, [key]: event.target.checked }))} className="mt-0.5 size-4 shrink-0 accent-primary focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary" /><span>{deliverable}</span></label></li>
      })}</ul></fieldset>}
      {phase.milestone && <p className="mt-4 rounded-xl border border-control-border bg-surface-soft p-3 text-sm leading-relaxed text-ink"><span className="font-bold">Milestone: </span>{phase.milestone}</p>}
      {phase.project_idea && <p className="mt-4 border-t border-line pt-3 text-sm leading-relaxed text-ink"><span className="font-semibold">Project idea: </span>{phase.project_idea}</p>}
    </article>)}
  </section>
}
