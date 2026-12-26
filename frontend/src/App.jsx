import { useEffect, useRef, useState } from 'react'
import { Link, Route, Routes, useLocation } from 'react-router-dom'
import { analyzeResume } from './api.js'
import Header from './components/Header.jsx'
import Footer from './components/Footer.jsx'
import AboutPage from './pages/AboutPage.jsx'
import AnalyzePage from './pages/AnalyzePage.jsx'
import FeaturesPage from './pages/FeaturesPage.jsx'
import Home from './pages/Home.jsx'
import HowItWorksPage from './pages/HowItWorksPage.jsx'
import OrganizationPage from './pages/OrganizationPage.jsx'
import BuilderPage from './pages/BuilderPage.jsx'

function ScrollToTop() {
  const { pathname } = useLocation()
  useEffect(() => {
    window.scrollTo({ top: 0, behavior: 'instant' })
  }, [pathname])
  return null
}

function NotFound() {
  return <main className="mx-auto max-w-3xl px-5 py-20 text-center sm:py-28">
    <p className="rl-eyebrow">Page not found</p>
    <h1 className="rl-display mt-3 text-4xl font-semibold text-ink">Let’s get you back on track.</h1>
    <p className="mx-auto mt-4 max-w-xl text-muted-strong">That address does not match a ResumeLens page.</p>
    <Link to="/" className="rl-primary-button mt-7 inline-flex min-h-12 items-center justify-center rounded-xl px-5 font-bold">Return to dashboard</Link>
  </main>
}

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

  return <div className="min-h-screen bg-page text-ink">
    <ScrollToTop />
    <Header />
    <Routes>
      <Route path="/" element={<Home result={result} onReset={reset} />} />
      <Route path="/analyze" element={<AnalyzePage key={formKey} result={result} error={error} loading={loading} onSubmit={submit} onCancel={() => controller.current?.abort()} onReset={reset} />} />
      <Route path="/how-it-works" element={<HowItWorksPage />} />
      <Route path="/features" element={<FeaturesPage />} />
      <Route path="/about" element={<AboutPage />} />
      <Route path="/organization" element={<OrganizationPage />} />
      <Route path="/builder" element={<BuilderPage />} />
      <Route path="*" element={<NotFound />} />
    </Routes>
    <Footer />
  </div>
}
