import { locale, tr } from './i18n'

const API_PREFIX = '/api/v1'

export class ApiError extends Error {
  status: number
  constructor(message: string, status: number) { super(message); this.status = status }
}

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers)
  const isFormData = typeof FormData !== 'undefined' && init.body instanceof FormData
  if (init.body && !isFormData && !headers.has('Content-Type')) headers.set('Content-Type', 'application/json')
  const response = await fetch(`${API_PREFIX}${path}`, { ...init, headers, credentials: 'include' })
  if (response.status === 204) return undefined as T
  const payload = await response.json().catch(() => null)
  if (!response.ok) {
    const detail = payload?.detail
    const message = typeof detail === 'string'
      ? detail
      : Array.isArray(detail) && detail.length
        ? detail.map((item: { loc?: unknown[]; msg?: string }) => `${(item.loc ?? []).slice(1).join('.') || tr('champ')} : ${item.msg ?? tr('invalide')}`).join(' · ')
        : tr('Erreur serveur ({0})', [response.status])
    throw new ApiError(typeof detail === 'string' ? tr(message) : message, response.status)
  }
  return payload as T
}

/** Parcourt toutes les pages d'une liste paginée (page_size max côté API = 100) pour ne jamais tronquer silencieusement. */
export async function fetchAll<T>(path: string, maxPages = 50): Promise<T[]> {
  const joiner = path.includes('?') ? '&' : '?'
  const items: T[] = []
  for (let page = 1; page <= maxPages; page += 1) {
    const result = await api<{ items: T[]; pages: number }>(`${path}${joiner}page=${page}&page_size=100`)
    items.push(...result.items)
    if (page >= result.pages) break
  }
  return items
}

export const fileUrl = (path: string) => `${API_PREFIX}${path}`

export const money = (value: string | number | null | undefined) =>
  new Intl.NumberFormat(locale(), { style: 'currency', currency: 'DZD', maximumFractionDigits: 0 }).format(Number(value ?? 0))

export const dateTime = (value: string | null | undefined) => value
  ? new Intl.DateTimeFormat(locale(), { dateStyle: 'medium', timeStyle: 'short' }).format(new Date(value))
  : '—'

export const dateOnly = (value: string | null | undefined) => {
  if (!value) return '—'
  const date = new Date(value.length <= 10 ? `${value}T12:00:00` : value)
  return Number.isNaN(date.getTime()) ? '—' : new Intl.DateTimeFormat(locale(), { dateStyle: 'medium' }).format(date)
}

export function statusLabel(status: string) {  // libellés traduits via tr() (voir ar.ts)
  const labels: Record<string, string> = {
    requested: 'Demandée', scheduled: 'Planifiée', in_progress: 'En cours', completed: 'Terminée', cancelled: 'Annulée',
    sent: 'Envoyé', accepted: 'Accepté', rejected: 'Refusé', invoiced: 'Facturé',
    issued: 'Émise', partially_paid: 'Part. payée', paid: 'Payée',
    active: 'Actif', out_of_service: 'Hors service', retired: 'Retiré', draft: 'Brouillon', paused: 'En pause', expired: 'Expiré',
    low: 'Faible', normal: 'Normale', high: 'Élevée', urgent: 'Urgente',
  }
  return tr(labels[status] ?? status)
}
