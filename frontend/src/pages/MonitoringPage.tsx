import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { AlertCircle, KeyRound, LineChart, Plus, RefreshCw, Thermometer } from 'lucide-react'
import { api, dateTime } from '../lib/api'
import type { IngestKey, MonitoringItem, Reading, ReadingResult, User } from '../lib/types'
import { Button, Empty, Field, Loading, Modal, PageTitle, Panel, PrimaryButton, TextInput } from '../components/ui'
import { locale, tr } from '../lib/i18n'

const stateInfo = (): Record<MonitoringItem['state'], { label: string; pill: string }> => ({
  ok: { label: tr("Dans la plage"), pill: 'pill-active' },
  alert: { label: tr("Hors plage"), pill: 'pill-overdue' },
  stale: { label: tr("Pas de relevé depuis 24 h"), pill: 'pill-paused' },
  no_data: { label: tr("Aucun relevé"), pill: 'pill-draft' },
})
const deg = (v: string | number | null | undefined) => v === null || v === undefined ? '—' : `\u2066${Number(v).toLocaleString(locale(), { maximumFractionDigits: 1 })} °C\u2069`
const range = (i: MonitoringItem) => tr('{0} à {1}', [deg(i.temp_min_c), deg(i.temp_max_c)])
const messageOf = (e: unknown) => e instanceof Error ? e.message : tr('Une erreur est survenue. Réessayez.')

export function MonitoringPage({ user }: { user: User }) {
  const [items, setItems] = useState<MonitoringItem[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [entry, setEntry] = useState<MonitoringItem | null>(null)
  const [history, setHistory] = useState<MonitoringItem | null>(null)
  const load = useCallback(async () => {
    setLoading(true)
    try { setItems(await api<MonitoringItem[]>('/monitoring/summary')); setError('') } catch (e) { setError(messageOf(e)) } finally { setLoading(false) }
  }, [])
  useEffect(() => { void load() }, [load])
  const alerts = items.filter(i => i.state === 'alert').length
  return <>
    <PageTitle title={tr("Surveillance")} subtitle={tr("Relevés de température des équipements qui ont une plage définie.")} action={<Button onClick={load}><RefreshCw size={16}/> {tr("Actualiser")}</Button>}/>
    {notice && <div className="alert alert-ok" role="status">{notice}</div>}
    {error && <div className="alert" role="alert"><AlertCircle size={17}/>{error}</div>}
    {loading ? <Loading/> : items.length === 0 ? <Panel><Empty title={tr("Aucun équipement surveillé")} text={tr("Renseignez une plage de température (minimum et maximum) dans la fiche d’un équipement pour le suivre ici.")}/></Panel> : <>
      <p className="muted" style={{ margin: '0 0 16px' }}>{alerts > 0 ? tr("{0} équipement(s) hors plage : une intervention urgente a été ouverte.", [alerts]) : tr("Tous les relevés récents sont dans la plage.")}</p>
      <div className="monitor-grid">{items.map(item => <article key={item.equipment_id} className={`panel monitor-card monitor-${item.state}`} aria-label={item.label}>
        <div className="int-card-head"><h2 className="int-title">{item.label}</h2><span className={`pill ${stateInfo()[item.state].pill}`}>{stateInfo()[item.state].label}</span></div>
        <div className="monitor-value" dir="ltr">{deg(item.last_value_c)}</div>
        <div className="secondary-cell">{item.last_at ? tr("Relevé du {0}", [dateTime(item.last_at)]) : tr("Pas encore de relevé")}{item.location ? ` · ${item.location}` : ''}</div>
        <div className="monitor-range"><Thermometer size={16} aria-hidden/> {tr("Plage admise :")} {range(item)}</div>
        {item.open_alert_intervention_id && <div className="monitor-open">{tr("Intervention urgente ouverte pour cet équipement.")}</div>}
        <div className="btn-row"><PrimaryButton onClick={() => { setEntry(item); setNotice('') }}><Plus size={16}/> {tr("Saisir un relevé")}</PrimaryButton><Button onClick={() => setHistory(item)}><LineChart size={16}/> {tr("Historique")}</Button></div>
      </article>)}</div>
    </>}
    {entry && <ReadingModal item={entry} onClose={() => setEntry(null)} onDone={async (msg) => { setEntry(null); setNotice(msg); await load() }}/>}
    {history && <HistoryModal item={history} canManage={user.role !== 'technician'} onClose={() => setHistory(null)}/>}
  </>
}

function ReadingModal({ item, onClose, onDone }: { item: MonitoringItem; onClose: () => void; onDone: (message: string) => Promise<void> }) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault(); setBusy(true); setError('')
    const value = String(new FormData(event.currentTarget).get('value_c') || '').replace(',', '.')
    try {
      const res = await api<ReadingResult>(`/equipment/${item.equipment_id}/readings`, { method: 'POST', body: JSON.stringify({ value_c: value }) })
      await onDone(res.alert_created ? tr('Relevé enregistré : hors plage. Une intervention urgente a été créée pour {0}.', [item.label]) : res.out_of_range ? tr('Relevé enregistré : hors plage, une intervention urgente est déjà ouverte.') : tr('Relevé enregistré : dans la plage.'))
    } catch (e) { setError(messageOf(e)) } finally { setBusy(false) }
  }
  return <Modal title={tr("Relevé · {0}", [item.label])} onClose={onClose}><form className="form-grid" onSubmit={submit}>
    <div className="form-span"><Field label={tr("Température lue (°C)")} hint={tr("Plage admise : {0}", [range(item)])}><TextInput name="value_c" inputMode="decimal" required autoFocus placeholder="-18,5" pattern="-?[0-9]+([.,][0-9])?" title={tr("Un nombre avec au plus une décimale, par exemple -18,5")}/></Field></div>
    {error && <div className="form-span"><div className="inline-error" role="alert"><AlertCircle size={15}/>{error}</div></div>}
    <div className="form-actions"><Button type="button" onClick={onClose}>{tr("Annuler")}</Button><PrimaryButton type="submit" disabled={busy}>{busy ? tr("Enregistrement...") : tr("Enregistrer le relevé")}</PrimaryButton></div>
  </form></Modal>
}

function Sparkline({ rows, min, max }: { rows: Reading[]; min: number | null; max: number | null }) {
  if (rows.length < 2) return <p className="muted" style={{ margin: 0 }}>{tr("Pas assez de relevés sur 24 h pour tracer une courbe.")}</p>
  const vals = rows.map(r => Number(r.value_c))
  const lo = Math.min(...vals, min ?? Infinity), hi = Math.max(...vals, max ?? -Infinity)
  const pad = (hi - lo || 1) * 0.15
  const y = (v: number) => 100 - ((v - (lo - pad)) / ((hi + pad) - (lo - pad))) * 100
  const t0 = new Date(rows[0].recorded_at).getTime(), t1 = new Date(rows[rows.length - 1].recorded_at).getTime()
  const x = (t: string) => t1 === t0 ? 0 : ((new Date(t).getTime() - t0) / (t1 - t0)) * 300
  const pts = rows.map(r => `${x(r.recorded_at).toFixed(1)},${y(Number(r.value_c)).toFixed(1)}`).join(' ')
  return <svg viewBox="0 0 300 100" className="spark" role="img" aria-label={tr("Courbe de {0} relevés, de {1} à {2}", [rows.length, deg(Math.min(...vals)), deg(Math.max(...vals))])} preserveAspectRatio="none">
    {min !== null && max !== null && <rect x="0" y={y(max)} width="300" height={Math.max(0, y(min) - y(max))} className="spark-band"/>}
    <polyline points={pts} className="spark-line" fill="none" vectorEffect="non-scaling-stroke"/>
    {rows.map(r => r.out_of_range && <circle key={r.id} cx={x(r.recorded_at)} cy={y(Number(r.value_c))} r="3.5" className="spark-dot"/>)}
  </svg>
}

function HistoryModal({ item, canManage, onClose }: { item: MonitoringItem; canManage: boolean; onClose: () => void }) {
  const [rows, setRows] = useState<Reading[] | null>(null)
  const [key, setKey] = useState('')
  const [error, setError] = useState('')
  useEffect(() => { api<Reading[]>(`/equipment/${item.equipment_id}/readings?hours=24`).then(setRows).catch(e => setError(messageOf(e))) }, [item.equipment_id])
  const gen = async () => {
    if (!window.confirm(tr('Générer une nouvelle clé remplace l’ancienne : le capteur actuel cessera d’envoyer des relevés. Continuer ?'))) return
    try { setKey((await api<IngestKey>(`/equipment/${item.equipment_id}/ingest-key`, { method: 'POST' })).key); setError('') } catch (e) { setError(messageOf(e)) }
  }
  const revoke = async () => { try { await api(`/equipment/${item.equipment_id}/ingest-key`, { method: 'DELETE' }); setKey(''); setError('') } catch (e) { setError(messageOf(e)) } }
  return <Modal title={tr("Historique · {0}", [item.label])} onClose={onClose}><div className="operations-stack">
    <section aria-label={tr("Dernières 24 heures")}>
      <div className="panel-heading"><div><h2>{tr("Dernières 24 heures")}</h2><p>{tr("Plage admise :")} {range(item)}</p></div></div>
      {!rows ? <Loading/> : <><Sparkline rows={rows} min={item.temp_min_c === null ? null : Number(item.temp_min_c)} max={item.temp_max_c === null ? null : Number(item.temp_max_c)}/>
        {rows.length > 0 && <div className="table-wrap" style={{ marginTop: 12, maxHeight: 220, overflowY: 'auto' }}><table style={{ minWidth: 0 }}><thead><tr><th>{tr("Date")}</th><th>{tr("Valeur")}</th><th>{tr("Source")}</th></tr></thead><tbody>{[...rows].reverse().slice(0, 30).map(r => <tr key={r.id}><td>{dateTime(r.recorded_at)}</td><td><span className={r.out_of_range ? 'priority-urgent' : ''} dir="ltr">{deg(r.value_c)}</span>{r.out_of_range && tr(" · hors plage")}</td><td>{r.source === 'device' ? tr("Capteur") : tr("Saisie")}</td></tr>)}</tbody></table></div>}</>}
    </section>
    {canManage && <section aria-label={tr("Capteur connecté")}>
      <div className="panel-heading"><div><h2>{tr("Capteur connecté")}</h2><p>{tr("Une passerelle ou un capteur peut envoyer ses relevés avec une clé propre à cet équipement.")}</p></div><KeyRound size={19}/></div>
      {key ? <div className="stack"><div className="alert alert-ok" role="status">{tr("Copiez cette clé maintenant : elle ne sera plus affichée.")}</div><div className="secret-code" dir="ltr">{key}</div></div> : null}
      <p className="muted" style={{ margin: '8px 0' }}>{tr("Envoi :")} <bdi dir="ltr"><code>{tr("POST /api/v1/ingest/readings")}</code></bdi> {tr("avec l’en-tête")} <bdi dir="ltr"><code>{tr("X-Device-Key")}</code></bdi> {tr("et le corps")} <bdi dir="ltr"><code>{tr("{\"value_c\": -18.5}")}</code></bdi>.</p>
      <div className="btn-row"><Button onClick={gen}><KeyRound size={16}/> {tr("Générer une clé")}</Button><Button onClick={revoke}>{tr("Révoquer la clé")}</Button></div>
    </section>}
    {error && <div className="inline-error" role="alert"><AlertCircle size={15}/>{error}</div>}
  </div></Modal>
}
