import Icon from './icons.jsx'

function Detail({ label, value, icon }) {
  return <div className="min-w-0 rounded-xl border border-line bg-surface p-4"><dt className="flex items-center gap-2 text-xs font-bold uppercase tracking-wide text-muted"><Icon name={icon} className="h-4 w-4 text-primary-text" />{label}</dt><dd className="mt-2 break-words text-sm font-semibold text-ink">{value || 'Not detected'}</dd></div>
}

function Chips({ label, values }) {
  return <div className="rounded-xl border border-line bg-surface p-4"><dt className="text-xs font-bold uppercase tracking-wide text-muted">{label}</dt><dd className="mt-3 flex flex-wrap gap-2">{values.length ? values.map((value) => <span key={value} className="rounded-full border border-line bg-surface-soft px-3 py-1.5 text-xs font-semibold capitalize text-ink">{value}</span>) : <span className="text-sm text-muted">None detected</span>}</dd></div>
}

export default function ProfileCard({ profile, months, languages, sectionsFound, sectionsMissing }) {
  const links = Object.values(profile.links || {})
  const experience = months == null ? 'Not determined' : `about ${Math.floor(months / 12)} years ${months % 12} months`
  return <section aria-labelledby="profile-title"><div className="mb-4 flex items-center gap-3"><span className="grid h-10 w-10 place-items-center rounded-xl bg-primary/10 text-primary-text"><Icon name="person" className="h-5 w-5" /></span><div><h2 id="profile-title" className="text-lg font-bold text-ink">Detected profile</h2><p className="text-xs text-muted">Detected details, not verified facts</p></div></div>
    <dl className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
      <Detail label="Name" value={profile.name} icon="person" /><Detail label="Designation" value={profile.designation} icon="briefcase" />
      <div className="rounded-xl border border-line bg-surface p-4"><dt className="text-xs font-bold uppercase tracking-wide text-muted">Email</dt><dd className="mt-2 break-all text-sm font-semibold text-ink">{profile.email || 'Not detected'}</dd>{profile.email_confidence === 'low' && profile.email && <p className="mt-2 text-xs font-semibold text-warning">This email may be misread. Please check it.</p>}</div>
      <Detail label="Phone" value={profile.phone} icon="person" /><Detail label="Address" value={profile.address} icon="layers" />
      <div className="rounded-xl border border-line bg-surface p-4"><dt className="text-xs font-bold uppercase tracking-wide text-muted">Links</dt><dd className="mt-2 flex flex-col gap-1 text-sm font-semibold text-ink">{links.length ? links.map((link) => <span key={link} className="break-all">{link}</span>) : 'Not detected'}</dd></div>
      <div className="rounded-xl border border-line bg-surface p-4"><dt className="text-xs font-bold uppercase tracking-wide text-muted">Experience estimate</dt><dd className="mt-2 text-sm font-semibold text-ink">{experience}</dd></div>
      <Chips label="Languages" values={languages} /><Chips label="Sections found" values={sectionsFound} /><Chips label="Sections missing" values={sectionsMissing} />
    </dl>
  </section>
}
