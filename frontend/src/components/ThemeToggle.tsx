import { useEffect, useState } from 'react'
import { Moon, Sun } from 'lucide-react'
import { tr } from '../lib/i18n'

const KEY = 'profix-theme'
export type Theme = 'light' | 'dark'

const read = (): Theme => {
  try { return localStorage.getItem(KEY) === 'dark' ? 'dark' : 'light' } catch { return 'light' }
}

/** Bascule clair ⇄ sombre. Le choix est gardé dans le navigateur. */
export function ThemeToggle({ className = '' }: { className?: string }) {
  const [theme, setTheme] = useState<Theme>(read)
  useEffect(() => {
    document.documentElement.dataset.theme = theme
    try { localStorage.setItem(KEY, theme) } catch { /* stockage indisponible */ }
  }, [theme])
  const next: Theme = theme === 'dark' ? 'light' : 'dark'
  const label = next === 'dark' ? tr('Sombre') : tr('Clair')
  const aria = next === 'dark' ? tr('Passer au thème sombre') : tr('Passer au thème clair')
  return <button type="button" className={`lang-toggle ${className}`.trim()} onClick={() => setTheme(next)} aria-label={aria} title={aria}>
    {theme === 'dark' ? <Sun size={18} aria-hidden /> : <Moon size={18} aria-hidden />}
    <span className="lang-label">{label}</span>
  </button>
}
