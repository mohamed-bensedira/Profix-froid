/// <reference types="vite/client" />
import { describe, expect, it } from 'vitest'
import { AR_PHRASES } from '../lib/ar'
import { tr } from '../lib/i18n'

// Sources de l'application (hors tests et dictionnaire), lues telles quelles par Vite.
const SOURCES = Object.entries(import.meta.glob('../**/*.{ts,tsx}', { query: '?raw', import: 'default', eager: true }) as Record<string, string>)
  .filter(([path]) => !path.includes('__tests__') && !path.endsWith('/ar.ts'))

// Phrases passées à tr() sous forme de littéraux (guillemets simples, doubles ou gabarit sans variable).
const RE = /\btr\(\s*(?:"((?:[^"\\]|\\.)*)"|'((?:[^'\\]|\\.)*)'|`([^`$\\]*)`)/g
// Libellés passés à tr() via une variable : listés ici car l'extraction ne les voit pas.
const DYNAMIC = [
  'Demandée', 'Planifiée', 'En cours', 'Terminée', 'Annulée', 'Envoyé', 'Accepté', 'Refusé', 'Facturé', 'Émise', 'Part. payée', 'Payée',
  'Actif', 'Hors service', 'Retiré', 'Brouillon', 'En pause', 'Expiré', 'Faible', 'Normale', 'Élevée', 'Urgente',
  'Espèces', 'Virement', 'Chèque', 'Carte', 'Autre',
  'Connexion par cookie sécurisé, mots de passe Argon2', 'Double authentification (MFA) et verrouillage après échecs', 'Rôles administrateur, gestionnaire, technicien',
  'Cloisonnement des données par agence', 'Journal d’audit des actions sensibles', 'Scripts de sauvegarde et de restauration',
  'Accueil',
  'Clients', 'Équipements', 'Contrats', 'Interventions', 'Planning', 'Stock', 'Devis', 'Factures',
]

describe('traductions arabes', () => {
  const keys = new Set<string>(DYNAMIC)
  for (const [, src] of SOURCES) {
    for (const m of src.matchAll(RE)) keys.add((m[1] ?? m[2] ?? m[3]).replace(/\\'/g, "'").replace(/\\"/g, '"'))
  }

  it('couvre toutes les phrases françaises passées à tr()', () => {
    const missing = [...keys].filter(k => !(k in AR_PHRASES))
    expect(missing).toEqual([])
  })

  it('conserve les mêmes variables {n} dans la traduction', () => {
    const vars = (s: string) => (s.match(/\{\d+\}/g) ?? []).sort().join(',')
    const bad = Object.entries(AR_PHRASES).filter(([fr, ar]) => vars(fr) !== vars(ar)).map(([fr]) => fr)
    expect(bad).toEqual([])
  })

  it('n’a pas de traduction vide ni de clé inutilisée', () => {
    expect(Object.values(AR_PHRASES).filter(v => !v.trim())).toEqual([])
    const unused = Object.keys(AR_PHRASES).filter(k => !keys.has(k))
    expect(unused).toEqual([])
  })

  it('remplace les variables et garde le français par défaut', () => {
    expect(tr('Bonjour, {0}.', ['Sami'])).toBe('Bonjour, Sami.')
    expect(tr('Phrase inconnue')).toBe('Phrase inconnue')
  })
})
