import { createContext, useContext, useEffect, useMemo, useState } from 'react'

const STORAGE_KEY = 'resumelens-theme'
const ThemeContext = createContext(null)

function systemTheme() {
  return window.matchMedia?.('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'
}

function initialTheme() {
  try {
    const saved = window.localStorage.getItem(STORAGE_KEY)
    if (saved === 'light' || saved === 'dark') return { theme: saved, persisted: true }
  } catch {
    // Theme still works for this session when storage is unavailable.
  }
  return { theme: document.documentElement.dataset.theme || systemTheme(), persisted: false }
}

export function ThemeProvider({ children }) {
  const [selection, setSelection] = useState(initialTheme)

  useEffect(() => {
    document.documentElement.dataset.theme = selection.theme
    document.documentElement.style.colorScheme = selection.theme
    if (!selection.persisted) return
    try {
      window.localStorage.setItem(STORAGE_KEY, selection.theme)
    } catch {
      // The selected theme remains active even when persistence is unavailable.
    }
  }, [selection])

  useEffect(() => {
    if (selection.persisted || !window.matchMedia) return undefined
    const preference = window.matchMedia('(prefers-color-scheme: dark)')
    const updateFromSystem = (event) => setSelection((current) => current.persisted
      ? current
      : { theme: event.matches ? 'dark' : 'light', persisted: false })
    preference.addEventListener?.('change', updateFromSystem)
    return () => preference.removeEventListener?.('change', updateFromSystem)
  }, [selection.persisted])

  const value = useMemo(() => ({
    theme: selection.theme,
    setTheme: (theme) => setSelection({ theme, persisted: true }),
  }), [selection.theme])
  return <ThemeContext.Provider value={value}>{children}</ThemeContext.Provider>
}

export function useTheme() {
  const context = useContext(ThemeContext)
  if (!context) throw new Error('useTheme must be used within ThemeProvider.')
  return context
}
