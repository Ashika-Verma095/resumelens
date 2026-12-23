import { Link } from 'react-router-dom'
import Icon from './icons.jsx'

export default function About() {
  return <section id="about" className="px-4 py-10 sm:px-7 sm:py-14">
    <div className="mx-auto max-w-7xl">
      <div className="grid gap-8 lg:grid-cols-[0.82fr_1.18fr]">
        <div className="rounded-2xl bg-primary p-6 text-on-primary sm:p-9"><p className="text-xs font-extrabold uppercase tracking-[0.16em] text-on-primary/75">About ResumeLens</p><h1 className="rl-display mt-4 text-4xl font-medium leading-tight sm:text-5xl">A more useful first read of your fit.</h1><p className="mt-5 text-base leading-7 text-on-primary/90">ResumeLens is for people making thoughtful career moves. It helps job seekers compare the experience in a resume with the requirements and language of a role they are considering.</p></div>
        <div className="flex flex-col justify-center gap-6 py-2 lg:px-6"><article><h2 className="rl-display text-2xl font-semibold text-ink">Clarity over certainty</h2><p className="mt-3 leading-7 text-muted-strong">A resume match is not a hiring decision. ResumeLens shows separate skill, text relevance, and structure signals so candidates can inspect the details and decide what deserves attention.</p></article><article className="border-t border-line pt-5"><h2 className="rl-display text-2xl font-semibold text-ink">Grounded in your own experience</h2><p className="mt-3 leading-7 text-muted-strong">Suggestions are intended to guide a closer review of what is already true. They should never be treated as a reason to claim a skill or experience that is not yours.</p></article><div className="flex flex-wrap gap-3"><Link to="/analyze" className="rl-primary-button inline-flex min-h-12 items-center gap-2 rounded-full px-5 font-bold">Analyze Resume <Icon name="arrow" className="h-4 w-4" /></Link><Link to="/how-it-works" className="inline-flex min-h-12 items-center rounded-full border border-control-border bg-surface px-5 font-semibold text-ink">How it works</Link></div></div>
      </div>
    </div>
  </section>
}
