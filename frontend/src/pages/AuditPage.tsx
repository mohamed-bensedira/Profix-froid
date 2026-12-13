import { useCallback, useEffect, useState } from 'react'
import { AlertCircle } from 'lucide-react'
import { api, dateTime } from '../lib/api'
import type { AuditLog, Page } from '../lib/types'
import { Button, Empty, Loading, PageTitle, Panel, SearchBox, SelectInput } from '../components/ui'
import { tr } from '../lib/i18n'

const groups = () => [['', tr('Toutes les actions')], ['auth.', tr('Authentification')], ['customer.', tr('Clients')], ['invoice.', tr('Factures')], ['quote.', tr('Devis')], ['stock.', tr('Stock')], ['user.', tr('Utilisateurs')]]

export function AuditPage() {
  const [data, setData] = useState<Page<AuditLog> | null>(null)
  const [actor, setActor] = useState('')
  const [action, setAction] = useState('')
  const [page, setPage] = useState(1)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const load = useCallback(async () => {
    setLoading(true)
    try {
      const params = new URLSearchParams({ page: String(page), page_size: '30' })
      if (actor) params.set('actor', actor)
      if (action) params.set('action', action)
      setData(await api<Page<AuditLog>>(`/audit-logs?${params}`)); setError('')
    } catch (err) { setError(err instanceof Error ? err.message : tr('Journal indisponible')) } finally { setLoading(false) }
  }, [actor, action, page])
  useEffect(() => { void load() }, [load])
  useEffect(() => { setPage(1) }, [actor, action])
  return <>
    <PageTitle title={tr("Journal d’audit")} subtitle={tr("Traçabilité des connexions, modifications sensibles et opérations de facturation.")} />
    <Panel>
      <div className="toolbar toolbar-wrap"><SearchBox value={actor} onChange={setActor} placeholder={tr("E-mail de l’acteur…")} /><div className="toolbar-right"><SelectInput value={action} onChange={e => setAction(e.target.value)} aria-label={tr("Type d’action")}>{groups().map(([value, label]) => <option key={value} value={value}>{label}</option>)}</SelectInput><span className="table-count">{data?.total ?? 0} {tr("évènement(s)")}</span></div></div>
      {error && <div className="inline-error" role="alert"><AlertCircle size={15} />{error}</div>}
      {loading ? <Loading /> : data && data.items.length ? <div className="table-wrap table-stack"><table><thead><tr><th>DATE</th><th>{tr("ACTEUR")}</th><th>{tr("ACTION")}</th><th>OBJET</th><th>{tr("DÉTAIL")}</th><th>IP</th></tr></thead><tbody>{data.items.map(row => <tr key={row.id}><td data-label="DATE">{dateTime(row.created_at)}</td><td data-label={tr("ACTEUR")}>{row.actor_email ?? '—'}</td><td data-label={tr("ACTION")} className="mono-cell">{row.action}</td><td data-label="OBJET">{row.entity_type ? `${row.entity_type} #${row.entity_id ?? ''}` : '—'}</td><td data-label={tr("DÉTAIL")} style={{ whiteSpace: 'normal', maxWidth: 320 }}>{row.detail ?? '—'}</td><td data-label="IP" className="mono-cell">{row.ip_address ?? '—'}</td></tr>)}</tbody></table></div> : <Empty title={tr("Aucun évènement")} text={tr("Aucune entrée ne correspond à ces filtres.")} />}
      {data && data.pages > 1 && <div className="pager"><Button disabled={page <= 1} onClick={() => setPage(page - 1)}>{tr("Précédent")}</Button><span>{tr("Page {0} / {1}", [page, data.pages])}</span><Button disabled={page >= data.pages} onClick={() => setPage(page + 1)}>{tr("Suivant")}</Button></div>}
    </Panel>
  </>
}
