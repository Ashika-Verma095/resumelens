import Icon from './icons.jsx'

function SectionList({ title, values, found }) {
  return <div><h3 className="mb-3 flex items-center gap-2 text-sm font-bold text-ink"><Icon name={found ? 'check' : 'layers'} className={`h-4 w-4 ${found ? 'text-matched' : 'text-muted'}`} />{title}</h3>
    {values.length ? <ul className="flex flex-wrap gap-2">{values.map((item) => <li key={item} className={`rounded-full border px-3 py-1 text-xs font-semibold capitalize ${found ? 'border-line bg-surface text-ink' : 'border-warning-line bg-warning-surface text-warning'}`}>{item}</li>)}</ul> : <p className="text-sm text-muted">None</p>}
  </div>
}

export default function SectionStatus({ found, missing }) {
  return <div className="grid gap-5 sm:grid-cols-2"><SectionList title="Sections found" values={found} found /><SectionList title="Sections missing" values={missing} found={false} /></div>
}
