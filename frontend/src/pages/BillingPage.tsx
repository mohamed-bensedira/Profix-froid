import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { AlertCircle, Ban, CheckCircle2, Download, FileText, Plus, Receipt, Send, Trash2, Wallet } from 'lucide-react'
import { api, dateOnly, fetchAll, fileUrl, money, statusLabel } from '../lib/api'
import { emptyLine, parseDecimal, paymentLabels, previewTotals } from '../lib/billing'
import type { Customer, Invoice, InvoiceSummary, LineInput, Page, PaymentMethod, Quote, QuoteStatus } from '../lib/types'
import { Button, Empty, Field, Loading, Modal, PageTitle, Panel, PrimaryButton, SearchBox, SelectInput, StatusPill, TextArea, TextInput } from '../components/ui'
import { tr } from '../lib/i18n'

type Tab = 'invoices' | 'quotes'
const messageOf = (error: unknown) => (error instanceof Error ? error.message : tr('Une erreur est survenue. Réessayez.'))
const today = () => new Date().toISOString().slice(0, 10)

function InlineError({ text }: { text: string }) { return <div className="inline-error" role="alert"><AlertCircle size={15} />{text}</div> }

function Pager({ page, pages, onPage }: { page: number; pages: number; onPage: (page: number) => void }) {
  if (pages <= 1) return null
  return <div className="pager"><Button disabled={page <= 1} onClick={() => onPage(page - 1)}>{tr("Précédent")}</Button><span>{tr("Page {0} / {1}", [page, pages])}</span><Button disabled={page >= pages} onClick={() => onPage(page + 1)}>{tr("Suivant")}</Button></div>
}

function LinesEditor({ lines, onChange, tva }: { lines: LineInput[]; onChange: (lines: LineInput[]) => void; tva: number }) {
  const totals = previewTotals(lines, tva)
  const update = (index: number, patch: Partial<LineInput>) => onChange(lines.map((line, i) => (i === index ? { ...line, ...patch } : line)))
  return <>
    <div className="lines-editor">
      {lines.map((line, index) => <div className="line-row" key={index}>
        <Field label={index === 0 ? tr("Désignation") : ''}><TextInput value={line.description} onChange={e => update(index, { description: e.target.value })} placeholder={tr("Ex. Remplacement compresseur")} required minLength={2} maxLength={300} /></Field>
        <Field label={index === 0 ? tr("Qté") : ''}><TextInput value={line.quantity} onChange={e => update(index, { quantity: e.target.value })} inputMode="decimal" required aria-label={tr("Quantité")} /></Field>
        <Field label={index === 0 ? tr("Prix unit. HT") : ''}><TextInput value={line.unit_price} onChange={e => update(index, { unit_price: e.target.value })} inputMode="decimal" required aria-label={tr("Prix unitaire HT")} /></Field>
        <button type="button" className="icon-button" aria-label={tr("Supprimer la ligne")} disabled={lines.length === 1} onClick={() => onChange(lines.filter((_, i) => i !== index))}><Trash2 size={15} /></button>
      </div>)}
      <div><Button type="button" onClick={() => onChange([...lines, emptyLine()])}><Plus size={14} /> {tr("Ajouter une ligne")}</Button></div>
    </div>
    <div className="totals-box"><div><span>{tr("Total HT")}</span><span>{money(totals.subtotal)}</span></div><div><span>{tr("TVA ({0} %)", [tva])}</span><span>{money(totals.tva)}</span></div><div className="grand"><span>{tr("Total TTC")}</span><span>{money(totals.total)}</span></div></div>
  </>
}

function DocumentForm({ kind, customers, onClose, onSaved }: { kind: Tab; customers: Customer[]; onClose: () => void; onSaved: () => Promise<void> }) {
  const [customerId, setCustomerId] = useState('')
  const [tva, setTva] = useState('19')
  const [lines, setLines] = useState<LineInput[]>([emptyLine()])
  const [notes, setNotes] = useState('')
  const [date, setDate] = useState('')
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const submit = async (event: FormEvent) => {
    event.preventDefault(); setSaving(true); setError('')
    const body: Record<string, unknown> = {
      customer_id: Number(customerId), tva_rate: tva, notes: notes.trim() || null,
      lines: lines.map(line => ({ description: line.description.trim(), quantity: String(parseDecimal(line.quantity)), unit_price: String(parseDecimal(line.unit_price)) })),
    }
    if (date) body[kind === 'quotes' ? 'valid_until' : 'due_date'] = date
    try { await api(kind === 'quotes' ? '/quotes' : '/invoices', { method: 'POST', body: JSON.stringify(body) }); await onSaved(); onClose() }
    catch (err) { setError(messageOf(err)) } finally { setSaving(false) }
  }
  return <Modal title={kind === 'quotes' ? tr("Nouveau devis") : tr("Nouvelle facture (brouillon)")} onClose={onClose}>
    <form className="form-grid" onSubmit={submit}>
      <div className="form-span"><Field label={tr("Client")}><SelectInput value={customerId} onChange={e => setCustomerId(e.target.value)} required><option value="">{tr("Sélectionner un client…")}</option>{customers.map(c => <option key={c.id} value={c.id}>{c.company_name}{c.nif ? '' : tr(" (NIF manquant)")}</option>)}</SelectInput></Field></div>
      <Field label={tr("TVA")}><SelectInput value={tva} onChange={e => setTva(e.target.value)}><option value="19">19 %</option><option value="9">9 %</option><option value="0">{tr("0 % (exonéré)")}</option></SelectInput></Field>
      <Field label={kind === 'quotes' ? tr("Valable jusqu’au") : tr("Échéance")} hint={tr("Laissez vide pour la valeur par défaut.")}><TextInput type="date" min={today()} value={date} onChange={e => setDate(e.target.value)} /></Field>
      <LinesEditor lines={lines} onChange={setLines} tva={Number(tva)} />
      <div className="form-span"><Field label={tr("Notes (visibles sur le document)")}><TextArea rows={2} maxLength={2000} value={notes} onChange={e => setNotes(e.target.value)} /></Field></div>
      {error && <div className="form-span"><InlineError text={error} /></div>}
      <div className="form-actions"><Button type="button" onClick={onClose}>{tr("Annuler")}</Button><PrimaryButton type="submit" disabled={saving || !customerId}>{saving ? tr("Enregistrement…") : tr("Enregistrer le brouillon")}</PrimaryButton></div>
    </form>
  </Modal>
}

function InvoiceDetail({ id, onClose, onChanged }: { id: number; onClose: () => void; onChanged: () => Promise<void> }) {
  const [invoice, setInvoice] = useState<Invoice | null>(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [amount, setAmount] = useState('')
  const [method, setMethod] = useState<PaymentMethod>('cash')
  const [reference, setReference] = useState('')
  const [reason, setReason] = useState('')
  const [cancelling, setCancelling] = useState(false)
  const load = useCallback(async () => { try { setInvoice(await api<Invoice>(`/invoices/${id}`)) } catch (err) { setError(messageOf(err)) } }, [id])
  useEffect(() => { void load() }, [load])
  const run = async (action: () => Promise<unknown>, closeAfter = false) => {
    setBusy(true); setError('')
    try { await action(); await onChanged(); if (closeAfter) onClose(); else await load() } catch (err) { setError(messageOf(err)) } finally { setBusy(false) }
  }
  if (!invoice) return <Modal title={tr("Facture")} onClose={onClose}>{error ? <InlineError text={error} /> : <Loading />}</Modal>
  const payable = invoice.status === 'issued' || invoice.status === 'partially_paid'
  return <Modal title={invoice.number ?? tr("Facture (brouillon)")} onClose={onClose}>
    <div className="stack">
      <div style={{ display: 'flex', gap: 10, alignItems: 'center', flexWrap: 'wrap' }}><StatusPill status={invoice.status} />{invoice.overdue && <span className="pill pill-overdue">{tr("En retard")}</span>}<span className="table-count">{tr("{0} · émise le {1} · échéance {2}", [invoice.customer_name, dateOnly(invoice.issue_date), dateOnly(invoice.due_date)])}</span></div>
      {invoice.period_start && <div className="table-count">{tr("Abonnement du {0} au {1}", [dateOnly(invoice.period_start), dateOnly(invoice.period_end)])}</div>}
      <div className="table-wrap"><table style={{ minWidth: 'min(480px, 100%)' }}><thead><tr><th>{tr("DÉSIGNATION")}</th><th>{tr("QTÉ")}</th><th>{tr("PU HT")}</th><th>{tr("TOTAL HT")}</th></tr></thead><tbody>{invoice.lines.map(line => <tr key={line.id}><td>{line.description}</td><td>{Number(line.quantity)}</td><td>{money(line.unit_price)}</td><td className="money-cell">{money(line.line_total)}</td></tr>)}</tbody></table></div>
      <div className="totals-box"><div><span>{tr("Total HT")}</span><span>{money(invoice.subtotal_ht)}</span></div><div><span>{tr("TVA ({0} %)", [Number(invoice.tva_rate)])}</span><span>{money(invoice.tva_amount)}</span></div><div className="grand"><span>{tr("Total TTC")}</span><span>{money(invoice.total_ttc)}</span></div><div><span>{tr("Déjà réglé")}</span><span>{money(invoice.amount_paid)}</span></div><div className="grand"><span>{tr("Reste à payer")}</span><span>{money(invoice.balance_due)}</span></div></div>
      {invoice.payments.length > 0 && <div><strong style={{ fontSize: 15 }}>{tr("Règlements")}</strong><div className="document-list" style={{ marginTop: 8 }}>{invoice.payments.map(p => <div key={p.id} className="panel-pad" style={{ border: '1px solid #edf0f2', borderRadius: 8, padding: '8px 11px', fontSize: 15 }}>{dateOnly(p.paid_on)} · {tr(paymentLabels[p.method])} · <strong>{money(p.amount)}</strong>{p.reference ? ` · ${p.reference}` : ''}</div>)}</div></div>}
      {invoice.cancel_reason && <div className="alert alert-error">{tr("Annulée : {0}", [invoice.cancel_reason])}</div>}
      {payable && <form className="form-grid" onSubmit={e => { e.preventDefault(); void run(() => api(`/invoices/${id}/payments`, { method: 'POST', body: JSON.stringify({ amount: String(parseDecimal(amount)), method, reference: reference.trim() || null }) })).then(() => { setAmount(''); setReference('') }) }}>
        <Field label={tr("Montant encaissé (DA)")}><TextInput value={amount} onChange={e => setAmount(e.target.value)} inputMode="decimal" placeholder={String(invoice.balance_due)} required /></Field>
        <Field label={tr("Mode de paiement")}><SelectInput value={method} onChange={e => setMethod(e.target.value as PaymentMethod)}>{Object.entries(paymentLabels).map(([value, label]) => <option key={value} value={value}>{label}</option>)}</SelectInput></Field>
        <div className="form-span"><Field label={tr("Référence (n° de chèque, virement…)")}><TextInput value={reference} onChange={e => setReference(e.target.value)} maxLength={120} /></Field></div>
        <div className="form-actions"><PrimaryButton type="submit" disabled={busy}><Wallet size={15} /> {tr("Enregistrer le règlement")}</PrimaryButton></div>
      </form>}
      {cancelling && <div className="stack"><Field label={tr("Motif d’annulation (obligatoire, conservé dans le journal)")}><TextInput value={reason} onChange={e => setReason(e.target.value)} minLength={5} maxLength={500} /></Field><div className="row-actions"><Button onClick={() => setCancelling(false)}>{tr("Retour")}</Button><Button disabled={busy || reason.trim().length < 5} onClick={() => void run(() => api(`/invoices/${id}/cancel`, { method: 'POST', body: JSON.stringify({ reason }) }))}><Ban size={14} /> {tr("Confirmer l’annulation")}</Button></div></div>}
      {error && <InlineError text={error} />}
      <div className="row-actions">
        {invoice.status === 'draft' && <><PrimaryButton disabled={busy} onClick={() => void run(() => api(`/invoices/${id}/issue`, { method: 'POST' }))}><Send size={14} /> {tr("Émettre (numéro définitif)")}</PrimaryButton><Button disabled={busy} onClick={() => { if (window.confirm(tr('Supprimer ce brouillon ?'))) void run(() => api(`/invoices/${id}`, { method: 'DELETE' }), true) }}><Trash2 size={14} /> {tr("Supprimer le brouillon")}</Button></>}
        {invoice.status !== 'draft' && <a className="btn" href={fileUrl(`/invoices/${id}/pdf`)} target="_blank" rel="noreferrer"><Download size={14} /> PDF</a>}
        {(invoice.status === 'issued') && !cancelling && <Button onClick={() => setCancelling(true)}><Ban size={14} /> {tr("Annuler la facture")}</Button>}
      </div>
    </div>
  </Modal>
}

const quoteTransitions = (): Record<QuoteStatus, { to: QuoteStatus; label: string }[]> => ({
  draft: [{ to: 'sent', label: tr("Marquer envoyé") }],
  sent: [{ to: 'accepted', label: tr("Accepté") }, { to: 'rejected', label: tr("Refusé") }],
  accepted: [], rejected: [], expired: [], invoiced: [],
})

export function BillingPage() {
  const [tab, setTab] = useState<Tab>('invoices')
  const [q, setQ] = useState('')
  const [status, setStatus] = useState('')
  const [overdue, setOverdue] = useState(false)
  const [page, setPage] = useState(1)
  const [invoices, setInvoices] = useState<Page<InvoiceSummary> | null>(null)
  const [quotes, setQuotes] = useState<Page<Quote> | null>(null)
  const [customers, setCustomers] = useState<Customer[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [creating, setCreating] = useState(false)
  const [detail, setDetail] = useState<number | null>(null)
  const [subscribing, setSubscribing] = useState(false)

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const params = new URLSearchParams({ page: String(page), page_size: '20' })
      if (q) params.set('q', q)
      if (status) params.set('status', status)
      if (tab === 'invoices') { if (overdue) params.set('overdue', 'true'); setInvoices(await api<Page<InvoiceSummary>>(`/invoices?${params}`)) }
      else setQuotes(await api<Page<Quote>>(`/quotes?${params}`))
      setError('')
    } catch (err) { setError(messageOf(err)) } finally { setLoading(false) }
  }, [tab, q, status, overdue, page])
  useEffect(() => { void load() }, [load])
  useEffect(() => { fetchAll<Customer>('/customers?active=true').then(setCustomers).catch(() => setCustomers([])) }, [])
  useEffect(() => { setPage(1) }, [tab, q, status, overdue])

  const quoteAction = async (action: () => Promise<unknown>) => { setError(''); try { await action(); await load() } catch (err) { setError(messageOf(err)) } }
  const generateSubscriptions = async () => {
    if (!window.confirm(tr('Générer les brouillons de factures d’abonnement pour le mois en cours ?'))) return
    setSubscribing(true); setError('')
    try {
      const result = await api<{ created: InvoiceSummary[]; skipped: number }>('/subscriptions/generate', { method: 'POST', body: JSON.stringify({}) })
      window.alert(tr('{0} brouillon(s) créé(s), {1} contrat(s) déjà facturé(s).', [result.created.length, result.skipped]))
      setTab('invoices')
      await load()
    } catch (err) { setError(messageOf(err)) } finally { setSubscribing(false) }
  }
  const statuses: string[] = tab === 'invoices' ? ['draft', 'issued', 'partially_paid', 'paid', 'cancelled'] : ['draft', 'sent', 'accepted', 'rejected', 'expired', 'invoiced']
  const current = tab === 'invoices' ? invoices : quotes

  return <>
    <PageTitle title={tr("Facturation")} subtitle={tr("Devis, factures numérotées sans trou, règlements et exports comptables.")} action={<div className="row-actions"><Button disabled={subscribing} onClick={() => void generateSubscriptions()}><Receipt size={15} /> {subscribing ? tr("Génération…") : tr("Factures d’abonnement")}</Button><a className="btn" href={fileUrl('/invoices/export.csv')}><Download size={15} /> {tr("Export factures (CSV)")}</a><PrimaryButton onClick={() => setCreating(true)}><Plus size={17} /> {tab === 'invoices' ? tr("Nouvelle facture") : tr("Nouveau devis")}</PrimaryButton></div>} />
    <Panel>
      <div className="tabs" role="tablist"><button role="tab" aria-selected={tab === 'invoices'} className={`tab ${tab === 'invoices' ? 'tab-active' : ''}`} onClick={() => { setTab('invoices'); setStatus('') }}><Receipt size={13} /> {tr("Factures")}</button><button role="tab" aria-selected={tab === 'quotes'} className={`tab ${tab === 'quotes' ? 'tab-active' : ''}`} onClick={() => { setTab('quotes'); setStatus('') }}><FileText size={13} /> {tr("Devis")}</button></div>
      <div className="toolbar toolbar-wrap"><SearchBox value={q} onChange={setQ} placeholder={tr("N° de document…")} /><div className="toolbar-right"><SelectInput value={status} onChange={e => setStatus(e.target.value)} aria-label={tr("Filtrer par statut")}><option value="">{tr("Tous les statuts")}</option>{statuses.map(s => <option key={s} value={s}>{statusLabel(s)}</option>)}</SelectInput>{tab === 'invoices' && <label className="check-field"><input type="checkbox" checked={overdue} onChange={e => setOverdue(e.target.checked)} /> {tr("En retard")}</label>}<span className="table-count">{current?.total ?? 0} {tr("document(s)")}</span></div></div>
      {error && <InlineError text={error} />}
      {loading ? <Loading /> : tab === 'invoices' ? (invoices && invoices.items.length ? <><div className="table-wrap has-cards"><table><thead><tr><th>N°</th><th>{tr("CLIENT")}</th><th>{tr("ÉMISE LE")}</th><th>{tr("ÉCHÉANCE")}</th><th>{tr("TOTAL TTC")}</th><th>{tr("RESTE DÛ")}</th><th>{tr("STATUT")}</th><th /></tr></thead><tbody>{invoices.items.map(row => <tr key={row.id}><td className="mono-cell">{row.number ?? tr("Brouillon")}</td><td className="primary-cell">{row.customer_name}</td><td>{dateOnly(row.issue_date)}</td><td>{dateOnly(row.due_date)}</td><td className="money-cell">{money(row.total_ttc)}</td><td className="money-cell">{money(row.balance_due)}</td><td><StatusPill status={row.status} />{row.overdue && <span className="pill pill-overdue" style={{ marginLeft: 6 }}>{tr("Retard")}</span>}</td><td><button className="action-link" onClick={() => setDetail(row.id)}>{tr("Ouvrir")}<span>›</span></button></td></tr>)}</tbody></table></div><div className="cards-list">{invoices.items.map(row => <article key={row.id} className="int-card" aria-label={row.number ?? tr("Brouillon")}><div className="int-card-head"><span className="mono-cell">{row.number ?? '—'}</span><StatusPill status={row.status} /></div><div className="int-card-meta"><span>{row.customer_name}</span><span>{dateOnly(row.issue_date)}</span></div><div className="int-card-meta"><span>{money(row.total_ttc)}</span><span>{tr("RESTE DÛ")} {money(row.balance_due)}</span></div>{row.overdue && <span className="pill pill-overdue">{tr("En retard")}</span>}<div className="int-card-actions"><Button onClick={() => setDetail(row.id)}>{tr("Ouvrir")}</Button></div></article>)}</div></> : <Empty title={tr("Aucune facture")} text={tr("Créez une facture ou générez-la depuis une intervention terminée.")} />)
        : (quotes && quotes.items.length ? <><div className="table-wrap has-cards"><table><thead><tr><th>N°</th><th>{tr("CLIENT")}</th><th>DATE</th><th>{tr("VALIDE JUSQU’AU")}</th><th>{tr("TOTAL TTC")}</th><th>{tr("STATUT")}</th><th>{tr("ACTIONS")}</th></tr></thead><tbody>{quotes.items.map(row => <tr key={row.id}><td className="mono-cell">{row.number}</td><td className="primary-cell">{row.customer_name}</td><td>{dateOnly(row.issue_date)}</td><td>{dateOnly(row.valid_until)}</td><td className="money-cell">{money(row.total_ttc)}</td><td><StatusPill status={row.status} /></td><td><div className="row-actions">{quoteTransitions()[row.status].map(t => <Button key={t.to} onClick={() => void quoteAction(() => api(`/quotes/${row.id}/status`, { method: 'POST', body: JSON.stringify({ status: t.to }) }))}>{t.label}</Button>)}{row.status === 'accepted' && <PrimaryButton onClick={() => void quoteAction(() => api(`/quotes/${row.id}/invoice`, { method: 'POST' }))}><CheckCircle2 size={13} /> {tr("Facturer")}</PrimaryButton>}<a className="btn" href={fileUrl(`/quotes/${row.id}/pdf`)} target="_blank" rel="noreferrer"><Download size={13} /> PDF</a></div></td></tr>)}</tbody></table></div><div className="cards-list">{quotes.items.map(row => <article key={row.id} className="int-card" aria-label={row.number}><div className="int-card-head"><span className="mono-cell">{row.number}</span><StatusPill status={row.status} /></div><div className="int-card-meta"><span>{row.customer_name}</span><span>{dateOnly(row.issue_date)}</span></div><div className="int-card-meta"><span>{money(row.total_ttc)}</span><span>{tr("VALIDE JUSQU’AU")} {dateOnly(row.valid_until)}</span></div><div className="int-card-actions"><div className="row-actions">{quoteTransitions()[row.status].map(t => <Button key={t.to} onClick={() => void quoteAction(() => api(`/quotes/${row.id}/status`, { method: 'POST', body: JSON.stringify({ status: t.to }) }))}>{t.label}</Button>)}{row.status === 'accepted' && <PrimaryButton onClick={() => void quoteAction(() => api(`/quotes/${row.id}/invoice`, { method: 'POST' }))}><CheckCircle2 size={13} /> {tr("Facturer")}</PrimaryButton>}<a className="btn" href={fileUrl(`/quotes/${row.id}/pdf`)} target="_blank" rel="noreferrer"><Download size={13} /> PDF</a></div></div></article>)}</div></> : <Empty title={tr("Aucun devis")} text={tr("Les devis acceptés se transforment en facture en un clic.")} />)}
      {current && <Pager page={current.page} pages={current.pages} onPage={setPage} />}
    </Panel>
    {creating && <DocumentForm kind={tab} customers={customers} onClose={() => setCreating(false)} onSaved={load} />}
    {detail !== null && <InvoiceDetail id={detail} onClose={() => setDetail(null)} onChanged={load} />}
  </>
}
