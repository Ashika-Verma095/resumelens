import { Link } from 'react-router-dom'
import Icon from './icons.jsx'

function ResumeSpecimen() {
  return <div aria-hidden="true" className="relative mx-auto grid w-full max-w-[38rem] items-center gap-4 sm:grid-cols-[1fr_0.72fr] sm:gap-0">
    <article className="rl-paper relative z-10 mx-auto w-full max-w-[20rem] -rotate-1 px-6 py-7 sm:translate-x-3 sm:px-7 sm:py-8">
      <div className="flex items-start justify-between gap-3 border-b rl-paper-rule pb-4">
        <div className="min-w-0 flex-1"><div className="mb-2 h-2 w-24 rounded-full bg-ink/75" /><div className="h-1.5 w-32 rounded-full bg-ink/20" /><div className="mt-2 h-1.5 w-24 rounded-full bg-ink/15" /></div>
        <div className="grid h-12 w-12 shrink-0 place-items-center rounded-full border rl-paper-rule"><div className="h-7 w-7 rounded-full bg-surface-soft" /></div>
      </div>
      <div className="mt-5 space-y-4">
        <section><p className="mb-2 text-[0.55rem] font-extrabold uppercase tracking-[0.18em] rl-paper-muted">Experience</p><div className="h-1.5 w-28 rounded-full bg-ink/65" /><div className="mt-2 h-1 w-20 rounded-full bg-ink/25" /><div className="mt-3 space-y-1.5"><div className="h-1 w-full rounded-full bg-ink/15" /><div className="h-1 w-[92%] rounded-full bg-ink/15" /><div className="h-1 w-[78%] rounded-full bg-ink/15" /></div></section>
        <section><p className="mb-2 text-[0.55rem] font-extrabold uppercase tracking-[0.18em] rl-paper-muted">Education</p><div className="h-1.5 w-24 rounded-full bg-ink/65" /><div className="mt-2 h-1 w-36 rounded-full bg-ink/20" /></section>
        <section><p className="mb-2 text-[0.55rem] font-extrabold uppercase tracking-[0.18em] rl-paper-muted">Skills</p><div className="flex flex-wrap gap-1.5"><span className="rl-paper-highlight h-5 w-12 rounded-sm" /><span className="rl-paper-highlight h-5 w-16 rounded-sm" /><span className="h-5 w-14 rounded-sm bg-surface-soft" /><span className="h-5 w-11 rounded-sm bg-surface-soft" /></div></section>
        <section><p className="mb-2 text-[0.55rem] font-extrabold uppercase tracking-[0.18em] rl-paper-muted">Selected projects</p><div className="h-1.5 w-32 rounded-full bg-ink/65" /><div className="mt-2 h-1 w-full rounded-full bg-ink/15" /><div className="mt-1.5 h-1 w-[83%] rounded-full bg-ink/15" /></section>
      </div>
      <div className="absolute bottom-4 right-5 h-1 w-7 rounded-full bg-primary/40" />
    </article>
    <aside className="relative z-20 -mt-2 ml-auto w-full max-w-[15rem] rounded-xl border border-line bg-surface p-4 shadow-xl sm:-ml-5 sm:mt-12 sm:mr-0 sm:translate-y-3">
      <p className="text-[0.62rem] font-extrabold uppercase tracking-[0.16em] text-primary-text">A considered review</p>
      <h2 className="rl-display mt-2 text-lg font-semibold leading-tight text-ink">A clearer view of the fit.</h2>
      <p className="mt-2 text-xs leading-relaxed text-muted-strong">Skills, experience, and structure signals are gathered in one place.</p>
      <div className="mt-4 space-y-2 border-t border-line pt-3 text-xs font-semibold text-ink"><div className="flex items-center justify-between"><span>Skills</span><span className="text-primary-text">Compared</span></div><div className="flex items-center justify-between"><span>Experience</span><span className="text-primary-text">Reviewed</span></div><div className="flex items-center justify-between"><span>Structure</span><span className="text-primary-text">Checked</span></div></div>
    </aside>
  </div>
}

export default function Hero() {
  return <section className="rl-hero-surface overflow-hidden">
    <div className="mx-auto grid max-w-7xl items-center gap-10 px-4 py-12 sm:px-7 sm:py-16 lg:grid-cols-[0.9fr_1.1fr] lg:gap-10 lg:py-[4.5rem]">
      <div className="relative z-10 py-2">
        <p className="rl-eyebrow">Resume analysis workspace</p>
        <h1 className="rl-display mt-4 max-w-[39rem] text-[2.7rem] font-medium leading-[1.06] tracking-tight text-ink sm:text-6xl">See how your experience fits the role.</h1>
        <p className="mt-5 max-w-xl text-base leading-7 text-muted-strong sm:text-lg sm:leading-8">Compare your resume with a job description, understand skill coverage, and identify the areas that deserve attention.</p>
        <div className="mt-7 flex flex-wrap gap-3">
          <Link to="/analyze" className="rl-primary-button inline-flex min-h-12 items-center gap-2 rounded-full px-6 font-bold shadow-sm">Analyze Resume <Icon name="arrow" className="h-5 w-5" /></Link>
          <Link to="/how-it-works" className="inline-flex min-h-12 items-center gap-2 rounded-full border border-control-border bg-surface px-5 font-semibold text-ink hover:bg-surface-soft">How It Works</Link>
        </div>
        <div className="mt-8 flex flex-wrap gap-x-5 gap-y-2 border-t border-line pt-5 text-sm font-medium text-muted-strong"><span className="inline-flex items-center gap-2"><Icon name="shield" className="h-4 w-4 text-primary-text" />Files processed in memory</span><span className="inline-flex items-center gap-2"><Icon name="check" className="h-4 w-4 text-primary-text" />Transparent analysis signals</span></div>
      </div>
      <div className="rl-hero-frame rounded-[1.6rem] px-4 py-5 sm:px-6 sm:py-7 lg:py-9"><ResumeSpecimen /></div>
    </div>
  </section>
}
