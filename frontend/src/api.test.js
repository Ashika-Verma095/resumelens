import { afterEach, describe, expect, it, vi } from 'vitest'
import { analyzeResume } from './api.js'

const file = new File(['synthetic'], 'resume.pdf', { type: 'application/pdf' })

function jsonResponse(payload, status = 200) {
  return new Response(JSON.stringify(payload), { status, headers: { 'Content-Type': 'application/json' } })
}

afterEach(() => {
  vi.unstubAllEnvs()
  vi.useRealTimers()
})

describe('analyzeResume API client', () => {
  it('posts multipart form fields and returns a successful response', async () => {
    vi.stubEnv('VITE_USE_MOCK', 'false')
    const body = { overall_score: 72 }
    global.fetch = vi.fn().mockResolvedValue(jsonResponse(body))
    await expect(analyzeResume(file, 'A valid synthetic job description', new AbortController().signal)).resolves.toEqual(body)
    const [url, options] = global.fetch.mock.calls[0]
    expect(url).toContain('/api/analyze')
    expect(options.method).toBe('POST')
    expect(options.body.get('resume_file')).toBe(file)
    expect(options.body.get('job_description')).toBe('A valid synthetic job description')
    expect(options.headers).toBeUndefined()
  })

  it.each([400, 413, 422, 500])('shows backend error for HTTP %s', async (status) => {
    vi.stubEnv('VITE_USE_MOCK', 'false')
    global.fetch = vi.fn().mockResolvedValue(jsonResponse({ error: `Problem ${status}` }, status))
    await expect(analyzeResume(file, 'jd', new AbortController().signal)).rejects.toThrow(`Problem ${status}`)
  })

  it('normalizes network failures to the friendly connection message', async () => {
    vi.stubEnv('VITE_USE_MOCK', 'false')
    global.fetch = vi.fn().mockRejectedValue(new TypeError('Failed to fetch'))
    await expect(analyzeResume(file, 'jd', new AbortController().signal)).rejects.toThrow('Could not reach the server. Check your connection and try again.')
  })

  it('handles request timeout and caller cancellation', async () => {
    vi.stubEnv('VITE_USE_MOCK', 'false')
    vi.useFakeTimers()
    global.fetch = vi.fn((_url, options) => new Promise((_resolve, reject) => options.signal.addEventListener('abort', () => reject(new DOMException('Aborted', 'AbortError')))))
    const timeoutPromise = analyzeResume(file, 'jd', new AbortController().signal)
    const assertion = expect(timeoutPromise).rejects.toThrow('Could not reach the server. Check your connection and try again.')
    await vi.advanceTimersByTimeAsync(90_000)
    await assertion

    const controller = new AbortController()
    const cancellation = analyzeResume(file, 'jd', controller.signal)
    controller.abort()
    await expect(cancellation).rejects.toMatchObject({ name: 'AbortError' })
  })

  it('returns the bundled fixture in mock mode without fetching', async () => {
    vi.stubEnv('VITE_USE_MOCK', 'true')
    vi.useFakeTimers()
    global.fetch = vi.fn()
    const pending = analyzeResume(file, 'jd', new AbortController().signal)
    await vi.advanceTimersByTimeAsync(450)
    const result = await pending
    expect(result).toHaveProperty('overall_score')
    expect(global.fetch).not.toHaveBeenCalled()
  })
})
