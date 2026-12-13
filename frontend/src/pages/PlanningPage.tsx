import { useCallback, useEffect, useMemo, useState } from 'react'
import { AlertCircle, ChevronLeft, ChevronRight } from 'lucide-react'
import { fetchAll } from '../lib/api'
import type { Customer, Intervention, User } from '../lib/types'
import { Button, Loading, PageTitle, Panel } from '../components/ui'
import { locale, tr } from '../lib/i18n'

const startOfWeek = (date: Date) => { const d = new Date(date); const day = (d.getDay() + 6) % 7; d.setDate(d.getDate() - day); d.setHours(0, 0, 0, 0); return d }
const sameDay = (a: Date, b: Date) => a.getFullYear() === b.getFullYear() && a.getMonth() === b.getMonth() && a.getDate() === b.getDate()
const time = (iso: string) => new Intl.DateTimeFormat(locale(), { hour: '2-digit', minute: '2-digit' }).format(new Date(iso))

export function PlanningPage({ user }: { user: User }) {
  const [weekStart, setWeekStart] = useState(() => startOfWeek(new Date()))
  const [rows, setRows] = useState<Intervention[]>([])
  const [customers, setCustomers] = useState<Map<number, string>>(new Map())
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const [scheduled, inProgress] = await Promise.all([fetchAll<Intervention>('/interventions?intervention_status=scheduled'), fetchAll<Intervention>('/interventions?intervention_status=in_progress')])
      setRows([...scheduled, ...inProgress].filter(row => row.scheduled_at))
      if (user.role !== 'technician') {
        const all = await fetchAll<Customer>('/customers?active=true')
        setCustomers(new Map(all.map(c => [c.id, c.company_name])))
      }
      setError('')
    } catch (err) { setError(err instanceof Error ? err.message : tr('Planning indisponible')) } finally { setLoading(false) }
  }, [user.role])
  useEffect(() => { void load() }, [load])

  const days = useMemo(() => Array.from({ length: 7 }, (_, i) => { const d = new Date(weekStart); d.setDate(d.getDate() + i); return d }), [weekStart])
  const label = new Intl.DateTimeFormat(locale(), { day: 'numeric', month: 'long' })
  const move = (weeks: number) => setWeekStart(prev => { const d = new Date(prev); d.setDate(d.getDate() + weeks * 7); return d })
  const unplanned = rows.filter(row => row.scheduled_at && new Date(row.scheduled_at) < new Date() && row.status === 'scheduled').length

  return <>
    <PageTitle title={tr("Planning")} subtitle={tr("Vue hebdomadaire des interventions planifiées et en cours.")} action={<div className="week-nav"><Button onClick={() => move(-1)} aria-label={tr("Semaine précédente")}><ChevronLeft size={16} /></Button><Button onClick={() => setWeekStart(startOfWeek(new Date()))}>{tr("Aujourd’hui")}</Button><Button onClick={() => move(1)} aria-label={tr("Semaine suivante")}><ChevronRight size={16} /></Button></div>} />
    <Panel>
      <div className="toolbar"><strong style={{ fontSize: 15 }}>{tr("Semaine du {0} au {1}", [label.format(days[0]), label.format(days[6])])}</strong>{unplanned > 0 && <span className="pill pill-overdue">{unplanned} {tr("planifiée(s) en retard")}</span>}</div>
      {error && <div className="inline-error" role="alert"><AlertCircle size={15} />{error}</div>}
      {loading ? <Loading /> : <div className="week-grid">{days.map(day => {
        const events = rows.filter(row => row.scheduled_at && sameDay(new Date(row.scheduled_at), day)).sort((a, b) => Date.parse(a.scheduled_at!) - Date.parse(b.scheduled_at!))
        return <div key={day.toISOString()} className={`day-col ${sameDay(day, new Date()) ? 'today' : ''}`}>
          <div className="day-head">{new Intl.DateTimeFormat(locale(), { weekday: 'long' }).format(day)}<small>{label.format(day)}</small></div>
          {events.length === 0 && <span className="table-count">{tr("Rien de prévu")}</span>}
          {events.map(ev => <div key={ev.id} className={`event-card ${ev.priority === 'urgent' ? 'urgent' : ''}`}><strong>{time(ev.scheduled_at!)} · {ev.title}</strong><span>{ev.reference}{customers.get(ev.customer_id) ? ` · ${customers.get(ev.customer_id)}` : ''}</span></div>)}
        </div>
      })}</div>}
    </Panel>
  </>
}
