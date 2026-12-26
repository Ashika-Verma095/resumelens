import { afterEach, describe, expect, it, vi } from 'vitest'
import { analyzeResume, buildAgentContext, downloadOrgReport, downloadResumePdf, downloadRoadmapPdf, requestRoadmap, screenResume, sendChat } from './api.js'
import sampleResponse from './mocks/sampleResponse.json'

const file = new File(['synthetic'], 'resume.pdf', { type: 'application/pdf' })

describe('Resume Builder PDF API', () => {
  it('sends the selected template and downloads the backend PDF', async () => {
    vi.stubEnv('VITE_USE_MOCK', 'false')
    global.fetch = vi.fn().mockResolvedValue(new Response(new Blob(['%PDF-synthetic']), { status: 200 }))
    vi.stubGlobal('URL', { createObjectURL: vi.fn(() => 'blob:resume'), revokeObjectURL: vi.fn() })
    let filename = ''
    vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(function () { filename = this.download })
    await downloadResumePdf({ name: 'Synthetic Candidate' }, 'minimal', new AbortController().signal)
    const request = global.fetch.mock.calls[0][1]
    expect(JSON.parse(request.body)).toEqual({ resume: { name: 'Synthetic Candidate' }, template: 'minimal' })
    expect(filename).toBe('resume.pdf')
  })
})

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

describe('Career Copilot API client', () => {
  it('builds only AgentContext fields from the analysis response', () => {
    const context = buildAgentContext({
      ...sampleResponse,
      candidate_profile: { name: 'Synthetic PII', email: 'private@example.invalid' },
      suggestions: [{ text: 'Do not include this text' }],
    })
    expect(Object.keys(context)).toEqual([
      'overall_score', 'keyword_match', 'semantic_similarity', 'structure_quality',
      'matched_keywords', 'missing_keywords', 'other_terms', 'sections_found',
      'sections_missing', 'skill_evidence', 'experience_months_estimate',
    ])
    expect(JSON.stringify(context)).not.toContain('Synthetic PII')
    expect(JSON.stringify(context)).not.toContain('private@example.invalid')
    expect(JSON.stringify(context)).not.toContain('Do not include this text')
  })

  it('posts the roadmap JSON with the backend field names', async () => {
    vi.stubEnv('VITE_USE_MOCK', 'false')
    global.fetch = vi.fn().mockResolvedValue(jsonResponse({ phases: [], source: 'rule' }))
    const context = buildAgentContext(sampleResponse)
    await requestRoadmap(context, 'Find a role', 8, new AbortController().signal)
    const [url, options] = global.fetch.mock.calls[0]
    expect(url).toContain('/api/career/roadmap')
    expect(options.headers).toEqual({ 'Content-Type': 'application/json' })
    expect(JSON.parse(options.body)).toEqual({ context, goal: 'Find a role', weeks: 8 })
  })

  it.each([429, 503, 504])('shows the backend error for career HTTP %s', async (status) => {
    vi.stubEnv('VITE_USE_MOCK', 'false')
    global.fetch = vi.fn().mockResolvedValue(jsonResponse({ error: `Problem ${status}` }, status))
    await expect(sendChat(buildAgentContext(sampleResponse), 'Question', [], null, new AbortController().signal)).rejects.toThrow(`Problem ${status}`)
  })

  it('trims chat history to the last eight messages in the request body', async () => {
    vi.stubEnv('VITE_USE_MOCK', 'false')
    global.fetch = vi.fn().mockResolvedValue(jsonResponse({ answer: 'Answer', source: 'rule' }))
    const context = buildAgentContext(sampleResponse)
    const history = Array.from({ length: 11 }, (_, index) => ({ role: 'user', content: `Message ${index}` }))
    await sendChat(context, 'Newest question', history, null, new AbortController().signal)
    const body = JSON.parse(global.fetch.mock.calls[0][1].body)
    expect(body.history).toHaveLength(8)
    expect(body.history[0].content).toBe('Message 3')
  })

  it('returns synthetic roadmap and chat data in mock mode without fetching', async () => {
    vi.stubEnv('VITE_USE_MOCK', 'true')
    vi.useFakeTimers()
    global.fetch = vi.fn()
    const context = buildAgentContext(sampleResponse)
    const roadmapPending = requestRoadmap(context, null, 8, new AbortController().signal)
    await vi.advanceTimersByTimeAsync(450)
    expect((await roadmapPending).phases.length).toBeGreaterThan(0)
    const chatPending = sendChat(context, 'What should I improve first?', [], null, new AbortController().signal)
    await vi.advanceTimersByTimeAsync(350)
    expect(await chatPending).toMatchObject({ source: 'rule', answer: expect.stringContaining('docker') })
    expect(global.fetch).not.toHaveBeenCalled()
  })

  it('downloads a PDF from the roadmap endpoint with the backend request shape', async () => {
    vi.stubEnv('VITE_USE_MOCK', 'false')
    global.fetch = vi.fn().mockResolvedValue(new Response(new Blob(['%PDF-synthetic'], { type: 'application/pdf' }), { status: 200 }))
    const createObjectURL = vi.fn(() => 'blob:roadmap')
    const revokeObjectURL = vi.fn()
    vi.stubGlobal('URL', { createObjectURL, revokeObjectURL })
    let downloadedName = ''
    vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(function () { downloadedName = this.download })
    const roadmap = { source: 'rule', phases: [] }
    await downloadRoadmapPdf(roadmap, 'Backend role', new AbortController().signal)
    const [url, options] = global.fetch.mock.calls[0]
    expect(url).toContain('/api/career/roadmap/pdf')
    expect(options.method).toBe('POST')
    expect(JSON.parse(options.body)).toEqual({ roadmap, goal: 'Backend role' })
    expect(downloadedName).toBe('roadmap.pdf')
    expect(createObjectURL).toHaveBeenCalledWith(expect.any(Blob))
    expect(revokeObjectURL).toHaveBeenCalledWith('blob:roadmap')
  })

  it.each([429, 503, 504])('surfaces roadmap PDF backend errors for HTTP %s', async (status) => {
    vi.stubEnv('VITE_USE_MOCK', 'false')
    global.fetch = vi.fn().mockResolvedValue(jsonResponse({ error: `PDF problem ${status}` }, status))
    await expect(downloadRoadmapPdf({ phases: [] }, null, new AbortController().signal)).rejects.toThrow(`PDF problem ${status}`)
  })

  it('does not create or download a fake PDF in mock mode', async () => {
    vi.stubEnv('VITE_USE_MOCK', 'true')
    global.fetch = vi.fn()
    await expect(downloadRoadmapPdf({ phases: [] }, null, new AbortController().signal)).rejects.toThrow('PDF generation requires the backend')
    expect(global.fetch).not.toHaveBeenCalled()
  })
})

describe('Organization API client', () => {
  it('uploads one resume and preserves backend errors', async () => {
    vi.stubEnv('VITE_USE_MOCK', 'false')
    const result = { candidate_name: null, overall_score: 55 }
    global.fetch = vi.fn().mockResolvedValue(jsonResponse(result))
    await expect(screenResume(file, 'A sufficiently long synthetic job description.', new AbortController().signal)).resolves.toEqual(result)
    const [url, options] = global.fetch.mock.calls[0]
    expect(url).toContain('/api/org/screen')
    expect(options.body.get('resume_file')).toBe(file)
    expect(options.body.get('job_description')).toContain('synthetic')
    global.fetch = vi.fn().mockResolvedValue(jsonResponse({ error: 'Busy' }, 503))
    await expect(screenResume(file, 'Valid synthetic description', new AbortController().signal)).rejects.toThrow('Busy')
  })

  it.each([429, 503, 504])('shows backend screening errors for HTTP %s', async (status) => {
    vi.stubEnv('VITE_USE_MOCK', 'false')
    global.fetch = vi.fn().mockResolvedValue(jsonResponse({ error: `Screening problem ${status}` }, status))
    await expect(screenResume(file, 'Synthetic role description', new AbortController().signal)).rejects.toThrow(`Screening problem ${status}`)
  })

  it('downloads a recruitment report PDF and reports backend errors', async () => {
    vi.stubEnv('VITE_USE_MOCK', 'false')
    global.fetch = vi.fn().mockResolvedValue(new Response(new Blob(['%PDF-report'], { type: 'application/pdf' }), { status: 200 }))
    const createObjectURL = vi.fn(() => 'blob:report')
    const revokeObjectURL = vi.fn()
    vi.stubGlobal('URL', { createObjectURL, revokeObjectURL })
    let filename = ''
    vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(function () { filename = this.download })
    const payload = { job_title: 'Synthetic role', shortlist_size: 1, total_uploaded: 1, total_processed: 1, candidates: [] }
    await downloadOrgReport(payload, new AbortController().signal)
    expect(global.fetch.mock.calls[0][0]).toContain('/api/org/report/pdf')
    expect(JSON.parse(global.fetch.mock.calls[0][1].body)).toEqual(payload)
    expect(filename).toBe('recruitment-report.pdf')
    expect(createObjectURL).toHaveBeenCalledWith(expect.any(Blob))
    expect(revokeObjectURL).toHaveBeenCalledWith('blob:report')
    global.fetch = vi.fn().mockResolvedValue(jsonResponse({ error: 'Report unavailable' }, 504))
    await expect(downloadOrgReport(payload, new AbortController().signal)).rejects.toThrow('Report unavailable')
  })

  it('returns a clearly labeled synthetic screen result in mock mode and never fakes a PDF', async () => {
    vi.stubEnv('VITE_USE_MOCK', 'true')
    vi.useFakeTimers()
    global.fetch = vi.fn()
    const pending = screenResume(file, 'synthetic JD', new AbortController().signal)
    await vi.advanceTimersByTimeAsync(500)
    expect((await pending).warnings[0]).toContain('Synthetic mock')
    await expect(downloadOrgReport({}, new AbortController().signal)).rejects.toThrow('PDF generation requires the backend')
    expect(global.fetch).not.toHaveBeenCalled()
  })
})
