import { Languages } from 'lucide-react'
import { useI18n } from '../lib/i18n'

/** Bascule FR ⇄ AR. Le libellé est écrit dans la langue vers laquelle on bascule. */
export function LangToggle({ className = '' }: { className?: string }) {
  const { lang, toggle } = useI18n()
  const label = lang === 'fr' ? 'العربية' : 'Français'
  return <button type="button" className={`lang-toggle ${className}`.trim()} onClick={toggle} lang={lang === 'fr' ? 'ar' : 'fr'}
    aria-label={lang === 'fr' ? 'Passer à l’arabe — التبديل إلى العربية' : 'Passer au français — التبديل إلى الفرنسية'}>
    <Languages size={18} aria-hidden /><span className="lang-label">{label}</span>
  </button>
}
