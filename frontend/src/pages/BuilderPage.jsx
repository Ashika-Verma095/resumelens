import { useRef, useState } from 'react'
import { downloadResumePdf, extractDraft, generateResume } from '../api.js'
import ErrorBanner from '../components/ErrorBanner.jsx'

const inputClass = 'mt-1 w-full rounded-xl border border-control-border bg-surface px-3 py-2.5 text-sm text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring'
const buttonClass = 'inline-flex min-h-11 items-center justify-center rounded-full px-5 text-sm font-bold focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring'

function TextField({ label, value, onChange, multiline = false }) {
  const Tag = multiline ? 'textarea' : 'input'
  return <label className="block text-sm font-semibold text-ink">{label}<Tag className={inputClass} value={value || ''} onChange={(event) => onChange(event.target.value)} rows={multiline ? 3 : undefined} /></label>
}

function EditableResume({ resume, onChange }) {
  function set(key, value) { onChange({ ...resume, [key]: value }) }
  function setItems(key, text) { set(key, text.split('\n').map((line) => line.trim()).filter(Boolean)) }
  return <div className="mt-6 grid gap-4 sm:grid-cols-2">
    <TextField label="Name" value={resume.name} onChange={(value) => set('name', value || null)} />
    <TextField label="Designation" value={resume.designation} onChange={(value) => set('designation', value || null)} />
    <TextField label="Email" value={resume.email} onChange={(value) => set('email', value || null)} />
    <TextField label="Phone" value={resume.phone} onChange={(value) => set('phone', value || null)} />
    <TextField label="Address" value={resume.address} onChange={(value) => set('address', value || null)} />
    <TextField label="Professional summary" multiline value={resume.summary} onChange={(value) => set('summary', value)} />
    <TextField label="Skills (one per line)" multiline value={(resume.skills || []).join('\n')} onChange={(value) => setItems('skills', value)} />
    <TextField label="Education (one line per entry)" multiline value={(resume.education || []).join('\n')} onChange={(value) => setItems('education', value)} />
    <TextField label="Experience (JSON; edit titles, companies, dates and bullets)" multiline value={JSON.stringify(resume.experience || [], null, 2)} onChange={(value) => { try { set('experience', JSON.parse(value)) } catch { /* retain last valid structured value */ } }} />
    <TextField label="Projects (JSON; edit names, technologies and bullets)" multiline value={JSON.stringify(resume.projects || [], null, 2)} onChange={(value) => { try { set('projects', JSON.parse(value)) } catch { /* retain last valid structured value */ } }} />
  </div>
}

export default function BuilderPage() {
  const [file, setFile] = useState(null)
  const [jobDescription, setJobDescription] = useState('')
  const [targetTitle, setTargetTitle] = useState('')
  const [draft, setDraft] = useState(null)
  const [resume, setResume] = useState(null)
  const [template, setTemplate] = useState('modern')
  const [source, setSource] = useState('rule')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState('')
  const controller = useRef(null)

  async function run(name, action) {
    controller.current = new AbortController()
    setBusy(name)
    setError('')
    try { await action(controller.current.signal) }
    catch (failure) { if (failure.name !== 'AbortError') setError(failure.message || 'The request failed.') }
    finally { setBusy(''); controller.current = null }
  }
  function validateInput() {
    if (jobDescription.length < 100 || jobDescription.length > 10_000) { setError('Job description must be 100 to 10,000 characters.'); return false }
    if (file && (!/\.(pdf|docx)$/i.test(file.name) || file.size > 5 * 1024 * 1024)) { setError('Choose a PDF or DOCX file no larger than 5 MB.'); return false }
    return true
  }
  function startExtract() {
    if (!validateInput()) return
    run('extract', async (signal) => { setDraft(await extractDraft(file, jobDescription, signal)); setResume(null) })
  }
  function startGenerate() {
    if (!draft) return
    run('generate', async (signal) => {
      const result = await generateResume(draft, jobDescription, targetTitle, signal)
      setResume(result.resume); setSource(result.source)
    })
  }

  return <main className="px-4 py-10 sm:px-7 sm:py-14"><div className="mx-auto max-w-5xl">
    <p className="rl-eyebrow">Resume Builder</p><h1 className="rl-display mt-2 text-4xl font-semibold text-ink">Build a role-focused resume from your facts.</h1>
    <p className="mt-3 max-w-3xl leading-7 text-muted-strong">Review the extracted draft, answer missing-information prompts, then edit and download the result. Unconfirmed details are never treated as facts.</p>
    <ErrorBanner message={error} />
    <section className="mt-7 rounded-2xl border border-line bg-surface p-5 sm:p-7" aria-labelledby="builder-input-title">
      <h2 id="builder-input-title" className="rl-display text-2xl font-semibold text-ink">A. Resume and role</h2>
      <div className="mt-5 grid gap-4"><label className="block text-sm font-semibold text-ink">Existing resume (optional)<input className={inputClass} type="file" accept=".pdf,.docx,application/pdf" onChange={(event) => setFile(event.target.files?.[0] || null)} /></label>
        <TextField label="Target job title (optional)" value={targetTitle} onChange={setTargetTitle} />
        <TextField label="Job description" multiline value={jobDescription} onChange={setJobDescription} />
        <div className="flex flex-wrap items-center gap-3"><button type="button" className={`${buttonClass} bg-primary text-on-primary disabled:opacity-50`} disabled={!!busy} onClick={startExtract}>Analyse Resume</button>{busy && <button type="button" className={`${buttonClass} border border-line text-ink`} onClick={() => controller.current?.abort()}>Cancel</button>}</div>
      </div>
    </section>
    {draft && <section className="mt-6 rounded-2xl border border-line bg-surface p-5 sm:p-7" aria-labelledby="builder-draft-title">
      <h2 id="builder-draft-title" className="rl-display text-2xl font-semibold text-ink">B. Confirm and edit your draft</h2>
      <EditableResume resume={draft} onChange={setDraft} />
      <h3 className="mt-6 text-lg font-bold text-ink">Missing-information checklist</h3>
      {draft.missing?.length ? <div className="mt-3 space-y-3">{draft.missing.map((item, index) => <label key={`${item.id}-${index}`} className="block rounded-xl border border-line bg-surface-soft p-4 text-sm font-medium text-ink">{item.question}<textarea className={inputClass} rows="2" value={item.answer || ''} onChange={(event) => setDraft({ ...draft, missing: draft.missing.map((entry, at) => at === index ? { ...entry, answer: event.target.value } : entry) })} /></label>)}</div> : <p className="mt-3 text-sm text-muted-strong">No missing-information questions were detected.</p>}
      <button type="button" className={`${buttonClass} mt-5 bg-primary text-on-primary disabled:opacity-50`} disabled={!!busy} onClick={startGenerate}>Generate Tailored Resume</button>
    </section>}
    {resume && <section className="mt-6 rounded-2xl border border-line bg-surface p-5 sm:p-7" aria-labelledby="builder-result-title">
      <div className="flex flex-wrap items-center justify-between gap-3"><div><p className="rl-eyebrow">{source === 'llm' ? 'AI-generated' : 'Rule-based fallback'}</p><h2 id="builder-result-title" className="rl-display mt-1 text-2xl font-semibold text-ink">C. Review and edit the result</h2></div></div>
      <p className="mt-3 rounded-xl border border-line bg-surface-soft p-3 text-sm text-muted-strong">Review everything: you are responsible for the accuracy of your resume. AI can rephrase but should never add facts you did not provide.</p>
      <EditableResume resume={resume} onChange={setResume} />
      <fieldset className="mt-6">
        <legend className="text-sm font-bold text-ink">Choose a resume template</legend>
        <div className="mt-3 grid gap-3 sm:grid-cols-3">
          {[
            ['modern', 'Modern', 'Professional navy accents with clean typography.', 'bg-primary'],
            ['minimal', 'Minimal', 'Classic black-and-white design with elegant spacing.', 'bg-neutral-700'],
            ['contemporary', 'Contemporary', 'Modern teal accents with distinctive section styling.', 'bg-teal-700'],
          ].map(([value, label, description, swatch]) => <label key={value} className={`flex cursor-pointer gap-3 rounded-xl border p-3 text-sm text-ink focus-within:ring-2 focus-within:ring-focus-ring ${template === value ? 'border-primary bg-surface-soft' : 'border-line bg-surface'}`}>
            <input className="mt-1 h-4 w-4 shrink-0 accent-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring" type="radio" name="resume-template" value={value} checked={template === value} onChange={() => setTemplate(value)} />
            <span><span className="flex items-center gap-2 font-bold"><span aria-hidden="true" className={`h-3 w-3 rounded-full ${swatch}`} />{label}</span><span className="mt-1 block text-xs leading-relaxed text-muted-strong">{description}</span></span>
          </label>)}
        </div>
      </fieldset>
      <div className="mt-5 flex flex-wrap gap-3"><button type="button" className={`${buttonClass} bg-primary text-on-primary disabled:opacity-50`} disabled={!!busy} onClick={() => run('pdf', (signal) => downloadResumePdf(resume, template, signal))}>{busy === 'pdf' ? 'Preparing PDF…' : 'Download PDF'}</button>{import.meta.env.VITE_USE_MOCK === 'true' && <span className="self-center text-sm text-muted-strong">Actual PDF generation requires the backend.</span>}</div>
    </section>}
    <p className="mt-6 text-xs leading-relaxed text-muted-strong">Resume files are processed in memory. Drafts and generated resumes remain in this page’s React state only.</p>
  </div></main>
}
