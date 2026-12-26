import sampleResponse from './mocks/sampleResponse.json'

const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000'
const REQUEST_TIMEOUT_MS = 90_000

/** Submit a resume and job description, or return the bundled demo response. */
export async function analyzeResume(file, jobDescription, signal) {
  if (import.meta.env.VITE_USE_MOCK === 'true') {
    await abortableDelay(450, signal)
    return structuredClone(sampleResponse)
  }

  const controller = new AbortController()
  const abort = () => controller.abort(signal?.reason)
  signal?.addEventListener('abort', abort, { once: true })
  if (signal?.aborted) abort()
  const timeout = setTimeout(() => controller.abort(new DOMException('Timed out', 'TimeoutError')), REQUEST_TIMEOUT_MS)
  try {
    const form = new FormData()
    form.append('resume_file', file)
    form.append('job_description', jobDescription)
    const response = await fetch(`${API_BASE_URL}/api/analyze`, {
      method: 'POST', body: form, signal: controller.signal,
    })
    const payload = await response.json().catch(() => ({}))
    if (!response.ok) throw new Error(typeof payload.error === 'string' ? payload.error : 'The analysis request failed.')
    return payload
  } catch (error) {
    if (signal?.aborted) throw error
    if (error instanceof Error && error.message && !(error instanceof TypeError) && error.name !== 'AbortError' && error.name !== 'TimeoutError') throw error
    throw new Error('Could not reach the server. Check your connection and try again.')
  } finally {
    clearTimeout(timeout)
    signal?.removeEventListener('abort', abort)
  }
}

const MOCK_BUILDER_DRAFT = {
  name: null, designation: null, email: null, phone: null, address: null, links: {}, summary: '',
  skills: [], education: [], experience: [], projects: [],
  missing: [{ id: 'projects', question: 'Do you have relevant projects to include? Add only projects you completed.', answer: null }],
}

/** Extract editable facts and a deterministic checklist; file is optional for manual entry. */
export async function extractDraft(file, jobDescription, signal) {
  if (import.meta.env.VITE_USE_MOCK === 'true') {
    await abortableDelay(350, signal)
    return structuredClone(MOCK_BUILDER_DRAFT)
  }
  const controller = new AbortController()
  const abort = () => controller.abort(signal?.reason)
  signal?.addEventListener('abort', abort, { once: true })
  if (signal?.aborted) abort()
  const timeout = setTimeout(() => controller.abort(new DOMException('Timed out', 'TimeoutError')), REQUEST_TIMEOUT_MS)
  try {
    const form = new FormData()
    if (file) form.append('resume_file', file)
    form.append('job_description', jobDescription)
    const response = await fetch(`${API_BASE_URL}/api/builder/extract`, { method: 'POST', body: form, signal: controller.signal })
    const body = await response.json().catch(() => ({}))
    if (!response.ok) throw new Error(typeof body.error === 'string' ? body.error : 'Draft extraction failed.')
    return body
  } catch (error) {
    if (signal?.aborted) throw error
    if (error instanceof Error && error.message && !(error instanceof TypeError) && error.name !== 'AbortError' && error.name !== 'TimeoutError') throw error
    throw new Error('Could not reach the server. Check your connection and try again.')
  } finally {
    clearTimeout(timeout)
    signal?.removeEventListener('abort', abort)
  }
}

/** Generate a fact-bounded resume or deterministic mock fallback. */
export async function generateResume(draft, jobDescription, targetTitle, signal) {
  if (import.meta.env.VITE_USE_MOCK === 'true') {
    await abortableDelay(450, signal)
    return { source: 'rule', resume: { ...draft, experience: [], projects: [], education: draft.education || [] } }
  }
  return postJson('/api/builder/generate', { draft, job_description: jobDescription, target_title: targetTitle || null }, signal)
}

/** Download the currently edited resume as a backend-generated PDF. */
export async function downloadResumePdf(resume, template = 'modern', signal) {
  if (import.meta.env.VITE_USE_MOCK === 'true') throw new Error('PDF generation requires the backend; mock mode does not create a PDF.')
  const controller = new AbortController()
  const abort = () => controller.abort(signal?.reason)
  signal?.addEventListener('abort', abort, { once: true })
  if (signal?.aborted) abort()
  const timeout = setTimeout(() => controller.abort(new DOMException('Timed out', 'TimeoutError')), REQUEST_TIMEOUT_MS)
  try {
    const response = await fetch(`${API_BASE_URL}/api/builder/pdf`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ resume, template }), signal: controller.signal })
    if (!response.ok) {
      const body = await response.json().catch(() => ({}))
      throw new Error(typeof body.error === 'string' ? body.error : 'The resume PDF request failed.')
    }
    const blob = await response.blob()
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = 'resume.pdf'
    document.body.append(link)
    link.click()
    link.remove()
    URL.revokeObjectURL(url)
  } catch (error) {
    if (signal?.aborted) throw error
    if (error instanceof Error && error.message && !(error instanceof TypeError) && error.name !== 'AbortError' && error.name !== 'TimeoutError') throw error
    throw new Error('Could not reach the server. Check your connection and try again.')
  } finally {
    clearTimeout(timeout)
    signal?.removeEventListener('abort', abort)
  }
}

/** Copy only the PII-free AgentContext fields from the analysis response. */
export function buildAgentContext(analysisResponse) {
  const scores = analysisResponse?.score_breakdown || {}
  const evidence = analysisResponse?.skill_evidence || {}
  return {
    overall_score: analysisResponse?.overall_score ?? 0,
    keyword_match: scores.keyword_match ?? null,
    semantic_similarity: scores.semantic_similarity ?? null,
    structure_quality: scores.structure_quality ?? null,
    matched_keywords: [...(analysisResponse?.matched_keywords || [])],
    missing_keywords: [...(analysisResponse?.missing_keywords || [])],
    other_terms: [...(analysisResponse?.other_terms || [])],
    sections_found: [...(analysisResponse?.sections_found || [])],
    sections_missing: [...(analysisResponse?.sections_missing || [])],
    skill_evidence: Object.fromEntries(Object.entries(evidence).map(([skill, sections]) => [skill, [...sections]])),
    experience_months_estimate: analysisResponse?.experience_months_estimate ?? null,
  }
}

/** Request a career roadmap using only the validated analysis summary. */
export async function requestRoadmap(context, goal, weeks, signal) {
  if (import.meta.env.VITE_USE_MOCK === 'true') {
    await abortableDelay(450, signal)
    const skills = context.missing_keywords.slice(0, 3)
    return {
      source: 'rule',
      phases: skills.length ? [{
        title: 'Build a focused foundation',
        weeks_label: `Weeks 1-${weeks}`,
        skills,
        actions: skills.map((skill) => `Learn the fundamentals of ${skill} from its official documentation.`),
        project_idea: `Create a small project that demonstrates practical use of ${skills.join(' and ')}.`,
        deliverables: [`Complete a focused practice task using ${skills.join(' and ')} and save a short record of the result.`],
        milestone: 'Complete the listed deliverable and review the evidence you can accurately show.',
      }] : [{
        title: 'Polish and evidence',
        weeks_label: `Weeks 1-${weeks}`,
        skills: [],
        actions: context.sections_missing.length
          ? context.sections_missing.slice(0, 3).map((section) => `Add a ${section} section if it reflects your background.`)
          : ['No catalog skill gaps or missing core sections were detected; review your analysis for context.'],
        project_idea: goal ? `Review your resume against this goal: ${goal}` : 'Review the resume against the target role and strengthen evidence where accurate.',
        deliverables: ['Review the detected sections and add accurate supporting detail where useful.'],
        milestone: 'Complete the review and identify one evidence-based improvement.',
      }],
    }
  }
  return postJson('/api/career/roadmap', { context, goal: goal || null, weeks }, signal)
}

/** Send a single career chat turn and its bounded, in-memory history. */
export async function sendChat(context, message, history, roadmap, signal) {
  if (import.meta.env.VITE_USE_MOCK === 'true') {
    await abortableDelay(350, signal)
    const answer = /improve|first|priority/i.test(message)
      ? `Start with the detected gaps: ${context.missing_keywords.slice(0, 3).join(', ') || 'none detected'}.`
      : /score|why/i.test(message)
        ? `Your overall score is ${context.overall_score}. Keyword match is ${context.keyword_match ?? 'not available'}, semantic similarity is ${context.semantic_similarity ?? 'not available'}, and structure quality is ${context.structure_quality ?? 'not available'}.`
        : roadmap
          ? `Your roadmap has ${roadmap.phases?.length || 0} phases. Use it as a guide and adapt it to your goals.`
          : 'I can answer from the analysis summary and detected skill gaps.'
    return { answer, source: 'rule' }
  }
  return postJson('/api/career/chat', { context, message, history: history.slice(-8), roadmap: roadmap || null }, signal)
}

/** Request the backend-generated roadmap PDF and download it in the browser. */
export async function downloadRoadmapPdf(roadmap, goal, signal) {
  if (import.meta.env.VITE_USE_MOCK === 'true') {
    throw new Error('PDF generation requires the backend. Turn off mock mode and connect to the backend to download a PDF.')
  }

  const controller = new AbortController()
  const abort = () => controller.abort(signal?.reason)
  signal?.addEventListener('abort', abort, { once: true })
  if (signal?.aborted) abort()
  const timeout = setTimeout(() => controller.abort(new DOMException('Timed out', 'TimeoutError')), REQUEST_TIMEOUT_MS)
  try {
    const response = await fetch(`${API_BASE_URL}/api/career/roadmap/pdf`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ roadmap, goal: goal || null }),
      signal: controller.signal,
    })
    if (!response.ok) {
      const body = await response.json().catch(() => ({}))
      throw new Error(typeof body.error === 'string' ? body.error : 'The PDF download request failed.')
    }
    const blob = await response.blob()
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = 'roadmap.pdf'
    document.body.append(link)
    link.click()
    link.remove()
    URL.revokeObjectURL(url)
  } catch (error) {
    if (signal?.aborted) throw error
    if (error instanceof Error && error.message && !(error instanceof TypeError) && error.name !== 'AbortError' && error.name !== 'TimeoutError') throw error
    throw new Error('Could not reach the server. Check your connection and try again.')
  } finally {
    clearTimeout(timeout)
    signal?.removeEventListener('abort', abort)
  }
}

/** Screen one candidate resume without retaining its bytes beyond this request. */
export async function screenResume(file, jobDescription, signal) {
  if (import.meta.env.VITE_USE_MOCK === 'true') {
    await abortableDelay(500, signal)
    return {
      candidate_name: null,
      overall_score: 72,
      keyword_match: 67,
      semantic_similarity: 74,
      structure_quality: 80,
      matched_keywords: [],
      missing_keywords: [],
      experience_months_estimate: null,
      warnings: ['Synthetic mock screening result; connect the backend for real analysis.'],
    }
  }
  const controller = new AbortController()
  const abort = () => controller.abort(signal?.reason)
  signal?.addEventListener('abort', abort, { once: true })
  if (signal?.aborted) abort()
  const timeout = setTimeout(() => controller.abort(new DOMException('Timed out', 'TimeoutError')), REQUEST_TIMEOUT_MS)
  try {
    const form = new FormData()
    form.append('resume_file', file)
    form.append('job_description', jobDescription)
    const response = await fetch(`${API_BASE_URL}/api/org/screen`, { method: 'POST', body: form, signal: controller.signal })
    const body = await response.json().catch(() => ({}))
    if (!response.ok) throw new Error(typeof body.error === 'string' ? body.error : 'The screening request failed.')
    return body
  } catch (error) {
    if (signal?.aborted) throw error
    if (error instanceof Error && error.message && !(error instanceof TypeError) && error.name !== 'AbortError' && error.name !== 'TimeoutError') throw error
    throw new Error('Could not reach the server. Check your connection and try again.')
  } finally {
    clearTimeout(timeout)
    signal?.removeEventListener('abort', abort)
  }
}

/** Request and download a recruitment report PDF from the backend. */
export async function downloadOrgReport(payload, signal) {
  if (import.meta.env.VITE_USE_MOCK === 'true') {
    throw new Error('PDF generation requires the backend. Turn off mock mode and connect to the backend to download a report.')
  }
  const controller = new AbortController()
  const abort = () => controller.abort(signal?.reason)
  signal?.addEventListener('abort', abort, { once: true })
  if (signal?.aborted) abort()
  const timeout = setTimeout(() => controller.abort(new DOMException('Timed out', 'TimeoutError')), REQUEST_TIMEOUT_MS)
  try {
    const response = await fetch(`${API_BASE_URL}/api/org/report/pdf`, {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload), signal: controller.signal,
    })
    if (!response.ok) {
      const body = await response.json().catch(() => ({}))
      throw new Error(typeof body.error === 'string' ? body.error : 'The recruitment report request failed.')
    }
    const blob = await response.blob()
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = 'recruitment-report.pdf'
    document.body.append(link)
    link.click()
    link.remove()
    URL.revokeObjectURL(url)
  } catch (error) {
    if (signal?.aborted) throw error
    if (error instanceof Error && error.message && !(error instanceof TypeError) && error.name !== 'AbortError' && error.name !== 'TimeoutError') throw error
    throw new Error('Could not reach the server. Check your connection and try again.')
  } finally {
    clearTimeout(timeout)
    signal?.removeEventListener('abort', abort)
  }
}

async function postJson(path, payload, signal) {
  const controller = new AbortController()
  const abort = () => controller.abort(signal?.reason)
  signal?.addEventListener('abort', abort, { once: true })
  if (signal?.aborted) abort()
  const timeout = setTimeout(() => controller.abort(new DOMException('Timed out', 'TimeoutError')), REQUEST_TIMEOUT_MS)
  try {
    const response = await fetch(`${API_BASE_URL}${path}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
      signal: controller.signal,
    })
    const body = await response.json().catch(() => ({}))
    if (!response.ok) throw new Error(typeof body.error === 'string' ? body.error : 'The request failed.')
    return body
  } catch (error) {
    if (signal?.aborted) throw error
    if (error instanceof Error && error.message && !(error instanceof TypeError) && error.name !== 'AbortError' && error.name !== 'TimeoutError') throw error
    throw new Error('Could not reach the server. Check your connection and try again.')
  } finally {
    clearTimeout(timeout)
    signal?.removeEventListener('abort', abort)
  }
}

function abortableDelay(milliseconds, signal) {
  return new Promise((resolve, reject) => {
    if (signal?.aborted) return reject(new DOMException('Cancelled', 'AbortError'))
    const timer = setTimeout(resolve, milliseconds)
    signal?.addEventListener('abort', () => {
      clearTimeout(timer)
      reject(new DOMException('Cancelled', 'AbortError'))
    }, { once: true })
  })
}
