import { useEffect, useState } from 'react'

export default function LoadingState({ onCancel }) {
  const [slow, setSlow] = useState(false)
  useEffect(() => {
    const timer = setTimeout(() => setSlow(true), 8000)
    return () => clearTimeout(timer)
  }, [])
  return <div className="flex items-center justify-between gap-4 rounded-2xl border border-line bg-surface-soft px-5 py-4 text-ink" role="status" aria-live="polite">
    <div><p className="font-semibold">Analyzing your resume…</p><p className="mt-1 text-sm text-muted-strong">Checking skills, structure, and role alignment.</p>{slow && <p className="mt-2 text-sm font-medium">The first analysis can take longer while models load.</p>}</div>
    <button type="button" onClick={onCancel} className="min-h-11 shrink-0 rounded-xl border border-control-border bg-surface px-4 py-2 text-sm font-semibold text-primary-text hover:bg-page">Cancel</button>
  </div>
}
