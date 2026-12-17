import { useMemo, useRef, useState } from 'react'
import Icon from './icons.jsx'

const MAX_FILE_BYTES = 5 * 1024 * 1024
const MAX_JD_CHARS = 10_000
const ACCEPTED_EXTENSIONS = ['.pdf', '.docx']

function validateFile(file) {
  if (!file) return 'Choose a PDF or DOCX resume.'
  if (!ACCEPTED_EXTENSIONS.some((extension) => file.name.toLowerCase().endsWith(extension))) return 'Only PDF and DOCX files are supported.'
  if (file.size > MAX_FILE_BYTES) return 'The resume must be 5 MB or smaller.'
  return ''
}

export default function UploadForm({ onSubmit, loading }) {
  const [file, setFile] = useState(null)
  const [jobDescription, setJobDescription] = useState('')
  const [fileError, setFileError] = useState('')
  const [dragging, setDragging] = useState(false)
  const fileInput = useRef(null)
  const jdError = jobDescription.length < 100 ? 'Enter at least 100 characters.' : jobDescription.length > MAX_JD_CHARS ? 'Use 10,000 characters or fewer.' : ''
  const valid = useMemo(() => file && !validateFile(file) && jobDescription.length >= 100 && jobDescription.length <= MAX_JD_CHARS, [file, jobDescription])

  function selectFile(candidate) {
    const message = validateFile(candidate)
    setFileError(message)
    setFile(message ? null : candidate)
  }

  function handleDrop(event) {
    event.preventDefault()
    setDragging(false)
    selectFile(event.dataTransfer.files?.[0] || null)
  }

  function openFilePicker(event) {
    if (event.type === 'keydown' && event.key !== 'Enter' && event.key !== ' ') return
    if (event.type === 'keydown') event.preventDefault()
    fileInput.current?.click()
  }

  function submit(event) {
    event.preventDefault()
    if (valid) onSubmit(file, jobDescription)
  }

  return <form onSubmit={submit} className="space-y-5">
    <div className="grid gap-4 lg:grid-cols-[0.85fr_1.15fr]">
      <section className="rounded-2xl border border-line bg-surface-soft p-4 sm:p-5" aria-label="Resume upload">
        <label id="resume-upload-label" htmlFor="resume-file" className="mb-3 block text-sm font-bold text-ink">Resume file</label>
        <div role="button" tabIndex={0} aria-label="Drop a resume or browse files" onClick={openFilePicker} onKeyDown={openFilePicker} onDragOver={(event) => { event.preventDefault(); setDragging(true) }} onDragLeave={() => setDragging(false)} onDrop={handleDrop}
          className={`flex min-h-56 cursor-pointer flex-col items-center justify-center rounded-2xl border-2 border-dashed px-5 py-6 text-center transition-colors ${dragging ? 'border-primary bg-surface text-primary-text' : 'border-control-border bg-surface text-ink hover:border-primary'}`}>
          <span className="mb-4 grid h-14 w-14 place-items-center rounded-2xl bg-primary/10 text-primary-text"><Icon name="upload" className="h-7 w-7" /></span>
          <span className="max-w-full break-all font-bold">{file ? file.name : 'Drop a resume or browse files'}</span><span className="mt-2 text-xs text-muted">PDF or DOCX · up to 5 MB</span>
        </div>
        <input ref={fileInput} id="resume-file" className="sr-only" type="file" accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document" onChange={(event) => selectFile(event.target.files?.[0] || null)} aria-describedby="file-help" />
        <p id="file-help" className={`mt-3 min-h-5 text-sm ${fileError ? 'font-semibold text-danger' : 'text-muted-strong'}`} aria-live="polite">{fileError || (file ? 'Resume ready to analyze.' : 'Your file is selected for this analysis only.')}</p>
      </section>
      <section className="rounded-2xl border border-line bg-surface p-4 sm:p-5" aria-label="Job description input">
        <div className="mb-3 flex items-center justify-between gap-3"><label id="job-description-label" htmlFor="job-description" className="text-sm font-bold text-ink">Job description</label><span className="rounded-full bg-surface-soft px-2.5 py-1 text-xs font-semibold tabular-nums text-muted-strong">{jobDescription.length.toLocaleString()} / 10,000</span></div>
        <textarea id="job-description" rows="9" value={jobDescription} onChange={(event) => setJobDescription(event.target.value)} placeholder="Paste the job description here…" className="min-h-56 w-full resize-y rounded-xl border border-control-border bg-surface px-4 py-3 text-sm leading-relaxed text-ink shadow-sm placeholder:text-muted" aria-describedby="jd-validation" />
        <p id="jd-validation" className={`mt-2 min-h-5 text-sm ${jdError ? 'text-muted-strong' : 'font-semibold text-matched'}`} aria-live="polite">{jdError || 'Job description length is valid.'}</p>
      </section>
    </div>
    <div className="flex flex-col gap-4 border-t border-line pt-5 sm:flex-row sm:items-center sm:justify-between">
      <p className="max-w-2xl text-xs leading-relaxed text-muted-strong">Your resume is analyzed in memory and not stored. When AI suggestions are enabled on the server, redacted resume text is sent to a third-party AI service.</p>
      <button type="submit" disabled={!valid || loading} className="rl-primary-button inline-flex min-h-12 shrink-0 items-center justify-center gap-2 rounded-xl px-6 font-bold shadow-sm">{loading ? 'Analyzing…' : 'Analyze resume'} {!loading && <Icon name="arrow" className="h-5 w-5" />}</button>
    </div>
  </form>
}
