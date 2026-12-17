import Icon from './icons.jsx'

function ChipList({ title, items, symbol, tone }) {
  return <section><h3 className="mb-3 text-sm font-semibold text-ink">{title}</h3>
    {items.length ? <ul className="flex flex-wrap gap-2">{items.map((item) => <li key={item} className={`inline-flex items-center gap-1.5 rounded-full border border-line px-3 py-1.5 text-sm ${tone}`}><span aria-hidden="true" className="font-bold">{symbol}</span>{item}</li>)}</ul> : <p className="text-sm text-muted">None detected</p>}
  </section>
}

export default function KeywordList({ matched, missing, otherTerms }) {
  return <div className="space-y-6">
    <ChipList title="Matched keywords" items={matched} symbol={<Icon name="check" className="h-4 w-4" />} tone="bg-matched-surface text-matched" />
    <ChipList title="Missing keywords" items={missing} symbol="−" tone="bg-missing-surface text-missing" />
    <ChipList title="Other terms in the job description (not scored)" items={otherTerms} symbol="·" tone="bg-surface-soft text-muted-strong" />
  </div>
}
