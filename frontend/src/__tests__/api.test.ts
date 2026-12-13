import { afterEach, describe, expect, it, vi } from 'vitest'
import { ApiError, api, dateOnly, fetchAll } from '../lib/api'
import { parseDecimal, previewTotals } from '../lib/billing'

afterEach(() => vi.restoreAllMocks())

const jsonResponse = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } })

describe('dateOnly', () => {
  it('affiche une date pure et un datetime ISO', () => {
    expect(dateOnly('2026-03-05')).not.toBe('—')
    expect(dateOnly('2026-03-05T10:00:00+00:00')).not.toBe('—')
  })
  it('ne plante jamais sur une valeur absente ou invalide (régression écran blanc)', () => {
    expect(dateOnly(null)).toBe('—')
    expect(dateOnly(undefined)).toBe('—')
    expect(dateOnly('n’importe quoi')).toBe('—')
  })
})

describe('api', () => {
  it('lève une ApiError avec le détail texte du serveur', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(jsonResponse({ detail: 'MFA_REQUIRED' }, 401))
    await expect(api('/auth/login')).rejects.toMatchObject({ message: 'MFA_REQUIRED', status: 401 })
    await expect(api('/auth/login')).rejects.toBeInstanceOf(ApiError)
  })
  it('met en forme les erreurs de validation 422', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(jsonResponse({ detail: [{ loc: ['body', 'phone'], msg: 'trop court' }] }, 422))
    await expect(api('/customers', { method: 'POST', body: '{}' })).rejects.toThrow('phone : trop court')
  })
  it('renvoie undefined sur 204', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(new Response(null, { status: 204 }))
    await expect(api('/auth/logout', { method: 'POST' })).resolves.toBeUndefined()
  })
})

describe('fetchAll', () => {
  it('parcourt toutes les pages sans tronquer à 100', async () => {
    const spy = vi.spyOn(globalThis, 'fetch')
      .mockResolvedValueOnce(jsonResponse({ items: [1, 2], pages: 3 }))
      .mockResolvedValueOnce(jsonResponse({ items: [3, 4], pages: 3 }))
      .mockResolvedValueOnce(jsonResponse({ items: [5], pages: 3 }))
    expect(await fetchAll<number>('/customers?active=true')).toEqual([1, 2, 3, 4, 5])
    expect(spy).toHaveBeenCalledTimes(3)
    expect(String(spy.mock.calls[2][0])).toContain('page=3&page_size=100')
  })
})

describe('billing preview', () => {
  it('calcule HT, TVA 19 % et TTC comme le serveur', () => {
    const totals = previewTotals([{ description: 'a', quantity: '1', unit_price: '8000' }, { description: 'b', quantity: '2,5', unit_price: '800' }], 19)
    expect(totals).toEqual({ subtotal: 10000, tva: 1900, total: 11900 })
  })
  it('tolère les saisies vides ou invalides', () => {
    expect(parseDecimal('')).toBe(0)
    expect(parseDecimal('abc')).toBe(0)
    expect(parseDecimal('12,5')).toBe(12.5)
  })
})
