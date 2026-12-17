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
