import { useRef, useState } from 'react'
import { analyzeResume } from './api.js'
import Home from './pages/Home.jsx'

export default function App() {
  const [result, setResult] = useState(null)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  const [formKey, setFormKey] = useState(0)
  const controller = useRef(null)

  async function submit(file, jd) {
    controller.current = new AbortController()
    setLoading(true)
    setError('')
    try {
      setResult(await analyzeResume(file, jd, controller.current.signal))
    } catch (failure) {
      if (failure.name !== 'AbortError') setError(failure.message || 'Could not reach the server. Check your connection and try again.')
    } finally {
      setLoading(false)
      controller.current = null
    }
  }

  function reset() {
    setResult(null)
    setError('')
    setFormKey((key) => key + 1)
  }

  return <Home key={formKey} result={result} error={error} loading={loading} onSubmit={submit} onCancel={() => controller.current?.abort()} onReset={reset} />
}
