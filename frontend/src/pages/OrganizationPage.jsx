import { useEffect, useRef, useState } from 'react'
import { downloadOrgReport, screenResume } from '../api.js'

const MAX_FILES = 100
const MAX_FILE_BYTES = 5 * 1024 * 1024

function experienceLabel(months) {
  return months == null ? 'Not determined' : `about ${Math.floor(months / 12)} years ${months % 12} months`
}

function scoreLabel(value) {
  return value == null ? 'N/A' : value
}

function resultSortValue(item, key) {
  if (key === 'candidate') return (item.result.candidate_name || item.file.name).toLocaleLowerCase()
  return item.result[key] ?? -1
}

export default function OrganizationPage() {
  const [jobTitle, setJobTitle] = useState('')
  const [jobDescription, setJobDescription] = useState('')
  const [shortlistSize, setShortlistSize] = useState(5)
  const [queue, setQueue] = useState([])
  const [formError, setFormError] = useState('')
  const [processing, setProcessing] = useState(false)
  const [reportLoading, setReportLoading] = useState(false)
  const [reportError, setReportError] = useState('')
  const [sort, setSort] = useState({ key: 'overall_score', direction: 'desc' })
  const [autoSelected, setAutoSelected] = useState(false)
  const controller = useRef(null)
  const reportController = useRef(null)
  const sessionEpoch = useRef(0)

  useEffect(() => () => {
    controller.current?.abort()
    reportController.current?.abort()
  }, [])

  function chooseFiles(event) {
    const selected = Array.from(event.target.files || [])
    setFormError('')
    setAutoSelected(false)
    if (selected.length > MAX_FILES) setFormError('A batch can include at most 100 resumes. The first 100 were kept.')
    setQueue(selected.slice(0, MAX_FILES).map((file, index) => {
      const id = `${index}-${file.name}-${file.size}-${file.lastModified}`
      const extension = file.name.toLowerCase().split('.').pop()
      let error = ''
      if (!['pdf', 'docx'].includes(extension)) error = 'Choose a PDF or DOCX file.'
      else if (file.size > MAX_FILE_BYTES) error = 'File exceeds the 5 MB limit.'
      return { id, file, status: error ? 'failed' : 'waiting', error, retryable: false, result: null, selected: false }
    }))
  }

  async function processItems(items) {
    if (!items.length || processing) return
    const active = new AbortController()
    const epoch = sessionEpoch.current
    controller.current = active
    setProcessing(true)
    setFormError('')
    for (const item of items) {
      if (active.signal.aborted) break
      setQueue((current) => current.map((entry) => entry.id === item.id
        ? { ...entry, status: 'processing', error: '' }
        : entry))
      try {
        const result = await screenResume(item.file, jobDescription, active.signal)
        setQueue((current) => current.map((entry) => entry.id === item.id
          ? { ...entry, status: 'done', error: '', retryable: false, result }
          : entry))
      } catch (error) {
        if (error.name === 'AbortError') {
          setQueue((current) => current.map((entry) => entry.id === item.id
            ? { ...entry, status: 'waiting', error: '' }
            : entry))
          break
        }
        setQueue((current) => current.map((entry) => entry.id === item.id
          ? { ...entry, status: 'failed', error: error.message || 'Screening failed.', retryable: true }
          : entry))
      }
    }
    if (!active.signal.aborted && epoch === sessionEpoch.current && !autoSelected) {
      setQueue((current) => {
        const best = current.filter((entry) => entry.result).sort((left, right) => right.result.overall_score - left.result.overall_score)
        const selectedIds = new Set(best.slice(0, shortlistSize).map((entry) => entry.id))
        return current.map((entry) => ({ ...entry, selected: selectedIds.has(entry.id) }))
      })
      setAutoSelected(true)
    }
    if (controller.current === active) controller.current = null
    setProcessing(false)
  }

  function startProcessing(event) {
    event.preventDefault()
    if (!jobTitle.trim()) {
      setFormError('Enter a job title.')
      return
    }
    if (jobDescription.length < 100 || jobDescription.length > 10_000) {
      setFormError('Job description must be 100 to 10,000 characters.')
      return
    }
    const waiting = queue.filter((entry) => entry.status === 'waiting')
    if (!waiting.length) {
      setFormError(queue.length ? 'There are no valid waiting resumes to process.' : 'Choose at least one resume.')
      return
    }
    processItems(waiting)
  }

  function retryFailed() {
    processItems(queue.filter((entry) => entry.status === 'failed' && entry.retryable))
  }

  function cancelProcessing() {
    controller.current?.abort()
  }

  function resetSession() {
    sessionEpoch.current += 1
    controller.current?.abort()
    reportController.current?.abort()
    reportController.current = null
    setJobTitle('')
    setJobDescription('')
    setShortlistSize(5)
    setQueue([])
    setFormError('')
    setReportError('')
    setReportLoading(false)
    setAutoSelected(false)
    setSort({ key: 'overall_score', direction: 'desc' })
  }

  function toggleSort(key) {
    setSort((current) => ({
      key,
      direction: current.key === key && current.direction === 'desc' ? 'asc' : 'desc',
    }))
  }

  function toggleCandidate(id, selected) {
    setQueue((current) => current.map((entry) => entry.id === id ? { ...entry, selected } : entry))
  }

  async function downloadReport() {
    const completed = queue.filter((entry) => entry.result)
    const overallRank = [...completed].sort((left, right) => right.result.overall_score - left.result.overall_score)
    const rankById = new Map(overallRank.map((entry, index) => [entry.id, index + 1]))
    const payload = {
      job_title: jobTitle,
      shortlist_size: shortlistSize,
      total_uploaded: queue.length,
      total_processed: completed.length,
      candidates: completed.map((entry) => ({ ...entry.result, selected: entry.selected, rank: rankById.get(entry.id) })),
    }
    reportController.current?.abort()
    const active = new AbortController()
    reportController.current = active
    setReportLoading(true)
    setReportError('')
    try {
      await downloadOrgReport(payload, active.signal)
    } catch (error) {
      if (error.name !== 'AbortError') setReportError(error.message || 'Could not download the report.')
    } finally {
      if (reportController.current === active) reportController.current = null
      setReportLoading(false)
    }
  }

  const doneCount = queue.filter((entry) => entry.status === 'done').length
  const processedCount = queue.filter((entry) => entry.status === 'done' || entry.status === 'failed').length
  const remainingCount = queue.length - processedCount
  const progress = queue.length ? Math.round(processedCount / queue.length * 100) : 0
  const completed = queue.filter((entry) => entry.result)
  const ranked = [...completed].sort((left, right) => right.result.overall_score - left.result.overall_score)
  const rankById = new Map(ranked.map((entry, index) => [entry.id, index + 1]))
  const visible = [...completed].sort((left, right) => {
    const difference = resultSortValue(left, sort.key) > resultSortValue(right, sort.key) ? 1 : resultSortValue(left, sort.key) < resultSortValue(right, sort.key) ? -1 : 0
    return sort.direction === 'asc' ? difference : -difference
  })
  const retryableCount = queue.filter((entry) => entry.status === 'failed' && entry.retryable).length

  return <main className="mx-auto max-w-7xl space-y-7 px-4 py-8 sm:px-7 sm:py-12">
    <header className="max-w-3xl"><p className="rl-eyebrow">Organisation workspace</p><h1 className="rl-display mt-2 text-3xl font-semibold text-ink sm:text-4xl">Recruitment screening</h1><p className="mt-3 leading-relaxed text-muted-strong">Compare resumes with a role using the same explainable ResumeLens scoring components. Resumes are processed in memory and are not stored.</p></header>

    <section className="rounded-2xl border border-line bg-surface p-4 shadow-sm sm:p-6" aria-labelledby="recruitment-form-title">
      <h2 id="recruitment-form-title" className="text-xl font-bold text-ink">Role and resumes</h2>
      <form onSubmit={startProcessing} className="mt-5 space-y-5">
        <div className="grid gap-4 sm:grid-cols-[minmax(0,1fr)_12rem]">
          <div><label htmlFor="org-job-title" className="mb-1.5 block text-sm font-semibold text-ink">Job title</label><input id="org-job-title" required maxLength={100} value={jobTitle} onChange={(event) => setJobTitle(event.target.value)} className="min-h-11 w-full rounded-xl border border-control-border bg-surface px-3 text-sm text-ink focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary" /></div>
          <div><label htmlFor="org-shortlist-size" className="mb-1.5 block text-sm font-semibold text-ink">Shortlist size</label><input id="org-shortlist-size" type="number" min={1} max={100} value={shortlistSize} onChange={(event) => setShortlistSize(Math.max(1, Math.min(100, Number(event.target.value) || 1)))} className="min-h-11 w-full rounded-xl border border-control-border bg-surface px-3 text-sm text-ink focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary" /></div>
        </div>
        <div><label htmlFor="org-job-description" className="mb-1.5 block text-sm font-semibold text-ink">Job description</label><textarea id="org-job-description" required minLength={100} maxLength={10_000} rows={6} value={jobDescription} onChange={(event) => setJobDescription(event.target.value)} className="w-full resize-y rounded-xl border border-control-border bg-surface px-4 py-3 text-sm leading-relaxed text-ink focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary" /><p className="mt-1 text-right text-xs tabular-nums text-muted-strong">{jobDescription.length} / 10,000</p></div>
        <div><label htmlFor="org-resumes" className="mb-1.5 block text-sm font-semibold text-ink">Resume files (PDF or DOCX, up to 100 files, 5 MB each)</label><input id="org-resumes" type="file" multiple accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document" onChange={chooseFiles} className="block min-h-11 w-full rounded-xl border border-control-border bg-surface p-2 text-sm text-ink file:mr-3 file:min-h-9 file:rounded-lg file:border-0 file:bg-surface-soft file:px-3 file:font-semibold file:text-primary-text focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary" /></div>
        {formError && <p role="alert" className="rounded-xl border border-warning-line bg-warning-surface p-3 text-sm font-semibold text-warning">{formError}</p>}
        <p className="rounded-xl border border-line bg-surface-soft p-3 text-sm text-muted-strong">100 resumes can take several minutes on the free server.</p>
        <div className="flex flex-wrap gap-3"><button type="submit" disabled={processing || !queue.length} className="rl-primary-button min-h-11 rounded-xl px-5 text-sm font-bold disabled:cursor-not-allowed disabled:opacity-50">{processing ? 'Processing resumes…' : 'Screen resumes'}</button>{processing && <button type="button" onClick={cancelProcessing} className="min-h-11 rounded-xl border border-control-border bg-surface px-4 text-sm font-semibold text-primary-text focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary">Cancel processing</button>}{retryableCount > 0 && !processing && <button type="button" onClick={retryFailed} className="min-h-11 rounded-xl border border-control-border bg-surface px-4 text-sm font-semibold text-primary-text focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary">Retry failed files ({retryableCount})</button>}</div>
      </form>
    </section>

    {queue.length > 0 && <section className="rounded-2xl border border-line bg-surface p-4 shadow-sm sm:p-6" aria-labelledby="queue-title">
      <div className="flex flex-wrap items-start justify-between gap-4"><div><h2 id="queue-title" className="text-xl font-bold text-ink">Processing queue</h2><p className="mt-1 text-sm text-muted-strong">Processed: {processedCount} · Successful: {doneCount} · Remaining: {remainingCount}</p></div><div className="flex items-center gap-3"><span className="text-sm font-semibold tabular-nums text-primary-text">{progress}%</span><button type="button" onClick={resetSession} className="min-h-10 rounded-lg border border-control-border bg-surface px-3 text-xs font-semibold text-primary-text focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary">Reset recruitment session</button></div></div>
      <div role="progressbar" aria-label="Resume processing progress" aria-valuemin="0" aria-valuemax="100" aria-valuenow={progress} className="mt-3 h-2 overflow-hidden rounded-full bg-surface-soft"><div className="h-full rounded-full bg-primary transition-[width]" style={{ width: `${progress}%` }} /></div>
      <ul className="mt-4 divide-y divide-line">{queue.map((entry) => <li key={entry.id} className="flex flex-wrap items-start justify-between gap-2 py-3 text-sm"><span className="min-w-0 break-all font-medium text-ink">{entry.file.name}</span><span className="font-semibold text-muted-strong">{entry.status === 'waiting' ? 'Waiting' : entry.status === 'processing' ? 'Processing' : entry.status === 'done' ? 'Done' : 'Failed'}</span>{entry.error && <span className="w-full text-warning">{entry.error}</span>}</li>)}</ul>
    </section>}

    {completed.length > 0 && <section className="space-y-4" aria-labelledby="org-results-title">
      <div className="flex flex-wrap items-end justify-between gap-4"><div><p className="rl-eyebrow">Human review required</p><h2 id="org-results-title" className="rl-display mt-1 text-2xl font-semibold text-ink">Candidate comparison</h2><p className="mt-2 text-sm text-muted-strong">Scores are decision support only. Review candidates manually before rejecting anyone.</p></div><div className="flex flex-wrap gap-2"><button type="button" onClick={downloadReport} disabled={reportLoading || remainingCount > 0 || !completed.some((entry) => entry.selected)} className="rl-primary-button min-h-11 rounded-xl px-4 text-sm font-bold disabled:cursor-not-allowed disabled:opacity-50">{reportLoading ? 'Preparing report…' : 'Download shortlist PDF'}</button><button type="button" onClick={resetSession} className="min-h-11 rounded-xl border border-control-border bg-surface px-4 text-sm font-semibold text-primary-text focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary">Reset recruitment session</button></div></div>
      {reportLoading && <div className="text-sm text-muted-strong" aria-live="polite">Generating report… <button type="button" onClick={() => reportController.current?.abort()} className="font-semibold text-primary-text underline">Cancel</button></div>}
      {reportError && <p role="alert" className="rounded-xl border border-warning-line bg-warning-surface p-3 text-sm font-semibold text-warning">{reportError}</p>}
      <div className="overflow-x-auto rounded-2xl border border-line bg-surface"><table className="min-w-[1050px] w-full border-collapse text-left text-sm"><thead className="bg-surface-soft text-ink"><tr><th scope="col" className="p-3">Rank</th><th scope="col" className="p-3"><button type="button" onClick={() => toggleSort('candidate')} className="font-bold underline">Candidate</button></th>{[['overall_score', 'Overall'], ['keyword_match', 'Keyword'], ['semantic_similarity', 'Semantic'], ['structure_quality', 'Structure']].map(([key, label]) => <th key={key} scope="col" className="p-3"><button type="button" onClick={() => toggleSort(key)} className="font-bold underline">{label}{sort.key === key ? (sort.direction === 'desc' ? ' ↓' : ' ↑') : ''}</button></th>)}<th scope="col" className="p-3">Experience</th><th scope="col" className="p-3">Select</th></tr></thead><tbody>{visible.map((entry) => <tr key={entry.id} className="border-t border-line align-top"><td className="p-3 font-semibold text-ink">{rankById.get(entry.id)}</td><td className="p-3"><details><summary className="cursor-pointer font-semibold text-primary-text">{entry.result.candidate_name || entry.file.name}</summary><div className="mt-2 min-w-52 space-y-2 text-xs text-muted-strong"><p><strong>Matched:</strong> {entry.result.matched_keywords?.join(', ') || 'None detected'}</p><p><strong>Missing:</strong> {entry.result.missing_keywords?.join(', ') || 'None detected'}</p>{entry.result.warnings?.map((warning, index) => <p key={index} className="text-warning"><strong>Warning:</strong> {warning}</p>)}</div></details></td><td className="p-3 text-ink">{scoreLabel(entry.result.overall_score)}</td><td className="p-3 text-ink">{scoreLabel(entry.result.keyword_match)}</td><td className="p-3 text-ink">{scoreLabel(entry.result.semantic_similarity)}</td><td className="p-3 text-ink">{scoreLabel(entry.result.structure_quality)}</td><td className="p-3 text-ink">{experienceLabel(entry.result.experience_months_estimate)}</td><td className="p-3"><input type="checkbox" aria-label={`Select ${entry.result.candidate_name || entry.file.name}`} checked={Boolean(entry.selected)} onChange={(event) => toggleCandidate(entry.id, event.target.checked)} className="size-5 accent-primary focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary" /></td></tr>)}</tbody></table></div>
    </section>}
  </main>
}
