import type { LineInput } from './types'

const cents = (value: number) => Math.round((value + Number.EPSILON) * 100) / 100

export const parseDecimal = (value: string) => {
  const parsed = Number(String(value).replace(',', '.').trim())
  return Number.isFinite(parsed) ? parsed : 0
}

/** Aperçu des totaux (le serveur reste la source de vérité et recalcule à l'enregistrement). */
export function previewTotals(lines: LineInput[], tvaRate: number) {
  const subtotal = cents(lines.reduce((sum, line) => sum + cents(parseDecimal(line.quantity) * parseDecimal(line.unit_price)), 0))
  const tva = cents(subtotal * tvaRate / 100)
  return { subtotal, tva, total: cents(subtotal + tva) }
}

export const emptyLine = (): LineInput => ({ description: '', quantity: '1', unit_price: '0' })

export const paymentLabels: Record<string, string> = { cash: 'Espèces', bank_transfer: 'Virement', cheque: 'Chèque', card: 'Carte', other: 'Autre' }
