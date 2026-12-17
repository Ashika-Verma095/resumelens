export default function WarningsBanner({ warnings }) {
  if (!warnings.length) return null
  return <aside aria-label="Analysis warnings" className="rounded-2xl border border-warning-line bg-warning-surface p-4 text-sm text-warning">
    <h2 className="mb-2 font-bold">Please review</h2><ul className="list-disc space-y-1 pl-5">{warnings.map((warning, index) => <li key={`${warning}-${index}`}>{warning}</li>)}</ul>
  </aside>
}
