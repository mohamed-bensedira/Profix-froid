import { Fragment, createContext, useContext, useEffect, useMemo, useState } from 'react'
import type { ReactNode } from 'react'
import { AR_PHRASES } from './ar'

export type Lang = 'fr' | 'ar'
const KEY = 'profix_lang'

const read = (): Lang => { try { return localStorage.getItem(KEY) === 'ar' ? 'ar' : 'fr' } catch { return 'fr' } }
// Langue courante, lisible hors composants (libellés, constantes, messages d'erreur).
let current: Lang = read()

/** Traduit une phrase française en arabe ; `{0}`, `{1}`… sont remplacés par `vars`. Sans traduction, la phrase française est conservée. */
export function tr(phrase: string, vars?: (string | number)[]): string {
  const base = current === 'ar' ? (AR_PHRASES[phrase] ?? phrase) : phrase
  return vars ? base.replace(/\{(\d+)\}/g, (_, i) => String(vars[Number(i)] ?? '')) : base
}

/** Locale Intl : chiffres latins en arabe (usage courant en Algérie). */
export const locale = () => (current === 'ar' ? 'ar-DZ-u-nu-latn' : 'fr-DZ')
export const currentLang = () => current

interface I18nCtx { lang: Lang; dir: 'ltr' | 'rtl'; toggle: () => void }
const Ctx = createContext<I18nCtx>({ lang: 'fr', dir: 'ltr', toggle: () => {} })

export function I18nProvider({ children }: { children: ReactNode }) {
  const [lang, setLang] = useState<Lang>(read)
  const dir = lang === 'ar' ? 'rtl' : 'ltr'
  current = lang
  useEffect(() => {
    try { localStorage.setItem(KEY, lang) } catch { /* stockage indisponible */ }
    document.documentElement.lang = lang
    document.documentElement.dir = dir
  }, [lang, dir])
  const value = useMemo<I18nCtx>(() => ({ lang, dir, toggle: () => setLang(l => (l === 'fr' ? 'ar' : 'fr')) }), [lang, dir])
  // key={lang} remonte tout l'arbre : les libellés calculés hors rendu sont retraduits.
  return <Ctx.Provider value={value}><Fragment key={lang}>{children}</Fragment></Ctx.Provider>
}

export const useI18n = (): I18nCtx => useContext(Ctx)
