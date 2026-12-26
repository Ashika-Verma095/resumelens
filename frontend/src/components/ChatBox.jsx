import ChatMarkdown from './ChatMarkdown.jsx'

export default function ChatBox({ messages, input, onInput, onSend, onStarter, onClear, loading, context }) {
  const starters = [
    'Show my ideal resume structure as a table.',
    'What should I improve first?',
    'Why is my keyword score what it is?',
  ]

  return <section className="space-y-4" aria-label="Career chat">
    <div className="flex flex-wrap items-center justify-between gap-3">
      <p className="text-xs leading-relaxed text-muted-strong">Answers are based only on your analysis summary, not your full resume. AI answers can be wrong.</p>
      <button type="button" onClick={onClear} disabled={loading && messages.length === 0} className="min-h-11 rounded-xl border border-control-border bg-surface px-3 text-sm font-semibold text-primary-text hover:bg-surface-soft disabled:cursor-not-allowed disabled:opacity-50 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary">Clear conversation</button>
    </div>
    <div aria-live="polite" aria-relevant="additions text" aria-busy={loading} className="max-h-80 space-y-3 overflow-y-auto rounded-2xl border border-line bg-surface-soft p-3 sm:p-4">
      {messages.length === 0 ? <p className="py-4 text-center text-sm text-muted-strong">Ask about your score, detected gaps, or a matched skill.</p> : messages.map((item, index) => <article key={`${item.role}-${index}`} className={`max-w-[92%] rounded-xl border p-3 text-sm leading-relaxed ${item.role === 'assistant' ? 'border-line bg-surface text-ink' : 'ml-auto border-control-border bg-surface-soft text-ink'}`}>
        {item.role === 'assistant' && <span className="mb-1 inline-flex rounded-full border border-line bg-surface-soft px-2 py-0.5 text-[11px] font-bold text-muted-strong">{item.source === 'llm' ? 'AI' : 'Rule'}</span>}
        {item.role === 'assistant' ? <ChatMarkdown>{item.content}</ChatMarkdown> : <p className="whitespace-pre-wrap break-words">{item.content}</p>}
      </article>)}
      {loading && <p className="px-2 text-sm font-medium text-muted-strong">Thinking…</p>}
    </div>
    {messages.length === 0 && <div className="flex flex-wrap gap-2" aria-label="Suggested questions">{starters.map((question) => <button key={question} type="button" disabled={loading} onClick={() => onStarter(question)} className="min-h-11 rounded-full border border-line bg-surface px-3 text-left text-xs font-semibold text-primary-text hover:bg-surface-soft disabled:opacity-50 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary">{question}</button>)}</div>}
    <form onSubmit={onSend} className="space-y-2">
      <label htmlFor="career-chat-message" className="text-sm font-semibold text-ink">Your question</label>
      <textarea id="career-chat-message" maxLength={500} rows={3} value={input} onChange={(event) => onInput(event.target.value)} placeholder="Ask a question about this analysis…" className="w-full resize-y rounded-xl border border-control-border bg-surface px-4 py-3 text-sm leading-relaxed text-ink placeholder:text-muted focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary" />
      <div className="flex flex-wrap items-center justify-between gap-3"><span className="text-xs tabular-nums text-muted-strong">{input.length} / 500</span><button type="submit" disabled={loading || !input.trim()} className="min-h-11 rounded-xl bg-primary px-5 text-sm font-bold text-white shadow-sm hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-50 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary">{loading ? 'Sending…' : 'Send'}</button></div>
    </form>
  </section>
}
