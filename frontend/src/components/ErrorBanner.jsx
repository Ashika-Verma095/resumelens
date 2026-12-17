export default function ErrorBanner({ message }) {
  if (!message) return null
  return <div role="alert" aria-live="assertive" className="mb-5 rounded-2xl border border-danger-line bg-danger-surface px-4 py-3 text-sm font-medium text-danger">{message}</div>
}
