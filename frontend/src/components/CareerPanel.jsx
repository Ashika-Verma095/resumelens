import { useRef, useState } from 'react'
import { buildAgentContext, downloadRoadmapPdf, requestRoadmap, sendChat } from '../api.js'
import ChatBox from './ChatBox.jsx'
import RoadmapView from './RoadmapView.jsx'

export default function CareerPanel({ analysisResponse }) {
  const [goal, setGoal] = useState('')
  const [weeks, setWeeks] = useState(8)
  const [roadmap, setRoadmap] = useState(null)
  const [roadmapLoading, setRoadmapLoading] = useState(false)
  const [roadmapError, setRoadmapError] = useState('')
  const [downloadLoading, setDownloadLoading] = useState(false)
  const [downloadError, setDownloadError] = useState('')
  const [messages, setMessages] = useState([])
  const [input, setInput] = useState('')
  const [chatLoading, setChatLoading] = useState(false)
  const [chatError, setChatError] = useState('')
  const roadmapController = useRef(null)
  const downloadController = useRef(null)
  const chatController = useRef(null)

  if (!analysisResponse) return null
  const context = buildAgentContext(analysisResponse)

  async function generateRoadmap(event) {
    event.preventDefault()
    roadmapController.current?.abort()
    const controller = new AbortController()
    roadmapController.current = controller
    setRoadmapLoading(true)
    setRoadmapError('')
    try {
      setRoadmap(await requestRoadmap(context, goal.trim() || null, weeks, controller.signal))
    } catch (error) {
      if (error.name !== 'AbortError') setRoadmapError(error.message || 'Could not create a roadmap.')
    } finally {
      if (roadmapController.current === controller) roadmapController.current = null
      setRoadmapLoading(false)
    }
  }

  async function submitChat(event, starter = null) {
    event?.preventDefault()
    const message = (starter ?? input).trim()
    if (!message || chatLoading) return
    const history = messages.slice(-8).map(({ role, content }) => ({ role, content }))
    const controller = new AbortController()
    chatController.current = controller
    setChatLoading(true)
    setChatError('')
    setMessages((current) => [...current, { role: 'user', content: message }])
    setInput('')
    try {
      const answer = await sendChat(context, message, history, roadmap, controller.signal)
      setMessages((current) => [...current, { role: 'assistant', content: answer.answer, source: answer.source }])
    } catch (error) {
      if (error.name !== 'AbortError') setChatError(error.message || 'Could not send your message.')
    } finally {
      if (chatController.current === controller) chatController.current = null
      setChatLoading(false)
    }
  }

  function clearConversation() {
    chatController.current?.abort()
    chatController.current = null
    setChatLoading(false)
    setChatError('')
    setMessages([])
    setInput('')
  }

  async function downloadRoadmap() {
    if (!roadmap) return
    downloadController.current?.abort()
    const controller = new AbortController()
    downloadController.current = controller
    setDownloadLoading(true)
    setDownloadError('')
    try {
      await downloadRoadmapPdf(roadmap, goal.trim() || null, controller.signal)
    } catch (error) {
      if (error.name !== 'AbortError') setDownloadError(error.message || 'Could not download the roadmap PDF.')
    } finally {
      if (downloadController.current === controller) downloadController.current = null
      setDownloadLoading(false)
    }
  }

  return <section aria-labelledby="career-copilot-title" className="mx-auto max-w-7xl px-4 pb-12 sm:px-7">
    <div className="rounded-2xl border border-line bg-surface p-4 shadow-sm sm:p-6 lg:p-8">
      <div className="mb-6 flex flex-wrap items-end justify-between gap-4 border-b border-line pb-5">
        <div><p className="rl-eyebrow">Career support</p><h2 id="career-copilot-title" className="rl-display mt-2 text-2xl font-semibold text-ink">Career Copilot</h2><p className="mt-2 max-w-2xl text-sm leading-relaxed text-muted-strong">Create a practical plan or ask a question using the summary from this analysis.</p></div>
        <span className="rounded-full border border-line bg-surface-soft px-3 py-1.5 text-xs font-semibold text-muted-strong">Analysis summary only</span>
      </div>
      <div className="grid gap-7 xl:grid-cols-2 xl:gap-9">
        <section aria-labelledby="career-roadmap-title" className="min-w-0 space-y-4">
          <div><h3 id="career-roadmap-title" className="text-lg font-bold text-ink">Career roadmap</h3><p className="mt-1 text-sm text-muted-strong">Build a bounded plan around detected gaps and your goal.</p></div>
          <form onSubmit={generateRoadmap} className="grid gap-3 sm:grid-cols-[minmax(0,1fr)_8rem_auto] sm:items-end">
            <div><label htmlFor="career-goal" className="mb-1.5 block text-sm font-semibold text-ink">Optional goal</label><input id="career-goal" maxLength={100} value={goal} onChange={(event) => setGoal(event.target.value)} className="min-h-11 w-full rounded-xl border border-control-border bg-surface px-3 text-sm text-ink focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary" placeholder="For example, prepare for a backend role" /></div>
            <div><label htmlFor="career-weeks" className="mb-1.5 block text-sm font-semibold text-ink">Timeline</label><select id="career-weeks" value={weeks} onChange={(event) => setWeeks(Number(event.target.value))} className="min-h-11 w-full rounded-xl border border-control-border bg-surface px-3 text-sm text-ink focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary">{[4, 8, 12, 16].map((value) => <option key={value} value={value}>{value} weeks</option>)}</select></div>
            <button type="submit" disabled={roadmapLoading} className="min-h-11 rounded-xl bg-primary px-4 text-sm font-bold text-white hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-50 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary">{roadmapLoading ? 'Generating…' : 'Generate roadmap'}</button>
          </form>
          <RoadmapView roadmap={roadmap} loading={roadmapLoading} error={roadmapError} downloadError={downloadError} downloadLoading={downloadLoading} onCancel={() => roadmapController.current?.abort()} onCancelDownload={() => downloadController.current?.abort()} onDownload={downloadRoadmap} />
        </section>
        <section aria-labelledby="career-chat-title" className="min-w-0 space-y-4 border-t border-line pt-6 xl:border-l xl:border-t-0 xl:pl-8 xl:pt-0">
          <div><h3 id="career-chat-title" className="text-lg font-bold text-ink">Ask about this analysis</h3><p className="mt-1 text-sm text-muted-strong">Questions are answered from the score, detected gaps, and skill evidence.</p></div>
          {chatError && <p role="alert" className="rounded-xl border border-warning-line bg-warning-surface p-3 text-sm font-semibold text-warning">{chatError}</p>}
          <ChatBox messages={messages} input={input} onInput={setInput} onSend={(event) => submitChat(event)} onStarter={(question) => submitChat(null, question)} onClear={clearConversation} loading={chatLoading} context={context} />
        </section>
      </div>
    </div>
  </section>
}
