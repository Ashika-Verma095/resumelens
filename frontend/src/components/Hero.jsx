import Icon from './icons.jsx'

export default function Hero() {
  return <section id="top" className="rl-hero-surface overflow-hidden border-b border-line">
    <div className="mx-auto grid max-w-7xl items-center gap-8 px-4 py-12 sm:px-7 sm:py-16 lg:grid-cols-[1.05fr_0.95fr] lg:gap-14 lg:py-20">
      <div>
        <p className="mb-4 inline-flex items-center gap-2 rounded-full border border-line bg-surface/80 px-3 py-1.5 text-xs font-bold uppercase tracking-[0.16em] text-primary-text"><span className="h-2 w-2 rounded-full bg-accent" />Resume analysis workspace</p>
        <h1 className="max-w-2xl text-4xl font-bold leading-tight tracking-tight text-ink sm:text-5xl lg:text-[3.5rem]">See how your resume lines up with the role.</h1>
        <p className="mt-5 max-w-xl text-base leading-relaxed text-muted-strong sm:text-lg">Compare your resume with a job description, understand skill coverage, and review specific areas that may need attention.</p>
        <div className="mt-7 flex flex-wrap gap-3">
          <a href="#workspace" className="rl-primary-button inline-flex min-h-12 items-center gap-2 rounded-xl px-5 font-bold shadow-sm">Analyze Resume <Icon name="arrow" className="h-5 w-5" /></a>
          <a href="#how-it-works" className="inline-flex min-h-12 items-center rounded-xl border border-control-border bg-surface px-5 font-bold text-ink hover:bg-surface-soft">How It Works</a>
        </div>
        <div className="mt-8 flex flex-wrap gap-x-5 gap-y-2 text-sm font-medium text-muted-strong"><span className="inline-flex items-center gap-2"><Icon name="shield" className="h-4 w-4 text-primary-text" />In-memory file processing</span><span className="inline-flex items-center gap-2"><Icon name="check" className="h-4 w-4 text-primary-text" />Skills and structure review</span></div>
      </div>
      <div aria-hidden="true" className="relative mx-auto w-full max-w-[34rem]">
        <div className="absolute -left-3 top-12 h-24 w-24 rounded-full bg-accent/15 blur-2xl" />
        <div className="absolute -right-2 bottom-5 h-32 w-32 rounded-full bg-primary/10 blur-2xl" />
        <svg viewBox="0 0 560 380" className="relative w-full overflow-visible">
          <rect x="36" y="28" width="485" height="326" rx="30" className="fill-surface-soft" />
          <rect x="76" y="48" width="238" height="298" rx="19" className="fill-surface" stroke="var(--rl-border)" strokeWidth="2" />
          <circle cx="111" cy="91" r="17" className="fill-primary/15" /><path d="M103 91h16m-8-8v16" className="stroke-primary" strokeWidth="2.5" strokeLinecap="round" />
          <rect x="143" y="79" width="113" height="8" rx="4" className="fill-ink/80" /><rect x="143" y="96" width="77" height="6" rx="3" className="fill-muted/45" />
          <rect x="96" y="130" width="196" height="51" rx="12" className="fill-surface-soft" /><rect x="111" y="143" width="66" height="6" rx="3" className="fill-muted/55" /><rect x="111" y="156" width="140" height="6" rx="3" className="fill-muted/30" />
          <rect x="96" y="197" width="196" height="79" rx="12" className="fill-surface-soft" /><rect x="111" y="211" width="61" height="6" rx="3" className="fill-muted/55" /><rect x="111" y="226" width="112" height="9" rx="4.5" className="fill-primary/30" /><rect x="111" y="245" width="152" height="6" rx="3" className="fill-muted/30" /><rect x="111" y="258" width="128" height="6" rx="3" className="fill-muted/30" />
          <rect x="96" y="291" width="62" height="22" rx="11" className="fill-matched-surface" /><rect x="166" y="291" width="84" height="22" rx="11" className="fill-matched-surface" /><rect x="258" y="291" width="34" height="22" rx="11" className="fill-accent/20" />
          <rect x="333" y="94" width="168" height="207" rx="22" className="fill-surface" stroke="var(--rl-border)" strokeWidth="2" />
          <circle cx="417" cy="165" r="47" fill="none" stroke="var(--rl-border)" strokeWidth="11" /><circle cx="417" cy="165" r="47" fill="none" stroke="var(--rl-primary)" strokeWidth="11" strokeLinecap="round" strokeDasharray="218 296" transform="rotate(-90 417 165)" />
          <path d="m408 166 7 7 14-16" fill="none" stroke="var(--rl-primary)" strokeWidth="4" strokeLinecap="round" strokeLinejoin="round" />
          <rect x="365" y="232" width="103" height="8" rx="4" className="fill-ink/70" /><rect x="381" y="250" width="71" height="6" rx="3" className="fill-muted/40" />
          <rect x="286" y="75" width="75" height="34" rx="12" className="fill-surface" stroke="var(--rl-border)" strokeWidth="2" /><path d="m302 92 5 5 10-11" fill="none" stroke="var(--rl-primary)" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" /><rect x="323" y="88" width="25" height="6" rx="3" className="fill-muted/45" />
          <circle cx="478" cy="73" r="7" className="fill-accent" /><circle cx="62" cy="293" r="6" className="fill-primary/60" />
        </svg>
      </div>
    </div>
  </section>
}
