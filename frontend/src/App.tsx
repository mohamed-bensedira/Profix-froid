import { useCallback, useEffect, useMemo, useState, type FormEvent, type ReactNode } from 'react'
import {
  Activity, AlertCircle, ArrowUpRight, CalendarClock, CloudSnow, FileText, LayoutDashboard, LogOut,
  Menu, Package, Plus, RefreshCw, ShieldCheck, Snowflake, Users, Wrench, Building2, Boxes, KeyRound, Paperclip, Download, Pencil, Receipt, Thermometer, CalendarDays, ScrollText, Lock, Settings2,
} from 'lucide-react'
import { api, dateOnly, dateTime, fetchAll, money, statusLabel } from './lib/api'
import { ErrorBoundary } from './components/ErrorBoundary'
import { BillingPage } from './pages/BillingPage'
import { PlanningPage } from './pages/PlanningPage'
import { SecurityPage } from './pages/SecurityPage'
import { AuditPage } from './pages/AuditPage'
import { MonitoringPage } from './pages/MonitoringPage'
import { Landing } from './pages/Landing'
import { LangToggle } from './components/LangToggle'
import { ThemeToggle } from './components/ThemeToggle'
import { ForgotPasswordScreen, LoginScreen, ResetPasswordScreen } from './pages/AuthScreens'
import type { Attachment, Branch, Contract, Customer, DashboardSummary, Equipment, Intervention, InterventionStatus, Page, Part, PartUsage, Role, StockMovement, User } from './lib/types'
import { Button, Empty, Field, Loading, Modal, PageTitle, Panel, PrimaryButton, SearchBox, SelectInput, StatusPill, TextArea, TextInput } from './components/ui'
import { locale, tr } from './lib/i18n'

type View = 'dashboard' | 'monitoring' | 'billing' | 'planning' | 'security' | 'audit' | 'customers' | 'equipment' | 'interventions' | 'contracts' | 'team' | 'branches' | 'parts'

function App() {
  const [user, setUser] = useState<User | null>(null)
  const [authLoading, setAuthLoading] = useState(true)
  const [activeView, setActiveView] = useState<View>('dashboard')
  const [sidebarOpen, setSidebarOpen] = useState(false)
  const [passwordOpen, setPasswordOpen] = useState(false)
  const [health, setHealth] = useState(true)

  useEffect(() => {
    api<User>('/auth/me').then(setUser).catch(() => setUser(null)).finally(() => setAuthLoading(false))
  }, [])

  const resetToken = useMemo(() => new URLSearchParams(window.location.search).get('reset_token'), [])
  const [authView, setAuthView] = useState<'landing' | 'login' | 'forgot' | 'reset'>(resetToken ? 'reset' : window.location.hash === '#connexion' ? 'login' : 'landing')

  const handleLogin = async (email: string, password: string, totp?: string) => {
    const authenticated = await api<User>('/auth/login', { method: 'POST', body: JSON.stringify({ email, password, ...(totp ? { totp_code: totp } : {}) }) })
    setUser(authenticated)
    setActiveView('dashboard')
  }

  useEffect(() => {
    if (!user) return
    const ping = () => fetch('/health/live', { credentials: 'include' }).then(r => setHealth(r.ok)).catch(() => setHealth(false))
    void ping(); const timer = window.setInterval(ping, 60000); return () => window.clearInterval(timer)
  }, [user])

  const handleLogout = async () => {
    try { await api('/auth/logout', { method: 'POST' }) } finally { setUser(null) }
  }

  if (authLoading) return <div className="screen-center"><Loading label={tr("Vérification de la session")}/></div>
  if (!user) {
    if (authView === 'reset' && resetToken) return <ResetPasswordScreen token={resetToken} onDone={() => { window.history.replaceState(null, '', window.location.pathname); setAuthView('login') }} />
    if (authView === 'forgot') return <ForgotPasswordScreen onBack={() => setAuthView('login')} />
    if (authView === 'landing') return <Landing onLogin={() => { window.history.replaceState(null, '', '#connexion'); setAuthView('login') }} />
    return <LoginScreen onLogin={handleLogin} onForgot={() => setAuthView('forgot')} onHome={() => { window.history.replaceState(null, '', window.location.pathname); setAuthView('landing') }} />
  }

  return (
    <div className="app-shell">
      {sidebarOpen && <button aria-label={tr("Fermer le menu")} className="sidebar-scrim" onClick={() => setSidebarOpen(false)} />}
      <aside className={`sidebar ${sidebarOpen ? 'sidebar-open' : ''}`}>
        <div className="brand-lockup"><div className="brand-symbol"><Snowflake size={22}/></div><div><strong>{tr("PROFIX")}<span>FROID</span></strong><small>{tr("OPERATIONS PLATFORM")}</small></div></div>
        <div className="workspace-label">{tr("ESPACE DE TRAVAIL")}</div>
        <nav className="nav-list">
          <NavItem icon={<LayoutDashboard size={18}/>} label={tr("Vue d'ensemble")} active={activeView === 'dashboard'} onClick={() => { setActiveView('dashboard'); setSidebarOpen(false) }}/>
          {user.role !== 'technician' && <>
            <NavItem icon={<Users size={18}/>} label={tr("Clients")} active={activeView === 'customers'} onClick={() => { setActiveView('customers'); setSidebarOpen(false) }}/>
            <NavItem icon={<Package size={18}/>} label={tr("Équipements")} active={activeView === 'equipment'} onClick={() => { setActiveView('equipment'); setSidebarOpen(false) }}/>
          </>}
          <NavItem icon={<Wrench size={18}/>} label={tr("Interventions")} active={activeView === 'interventions'} onClick={() => { setActiveView('interventions'); setSidebarOpen(false) }}/>
          <NavItem icon={<Thermometer size={18}/>} label={tr("Surveillance")} active={activeView === 'monitoring'} onClick={() => { setActiveView('monitoring'); setSidebarOpen(false) }}/>
          <NavItem icon={<CalendarDays size={18}/>} label={tr("Planning")} active={activeView === 'planning'} onClick={() => { setActiveView('planning'); setSidebarOpen(false) }}/>
          <NavItem icon={<Boxes size={18}/>} label={tr("Pièces & stock")} active={activeView === 'parts'} onClick={() => { setActiveView('parts'); setSidebarOpen(false) }}/>
          {user.role !== 'technician' && <>
            <NavItem icon={<Receipt size={18}/>} label={tr("Facturation")} active={activeView === 'billing'} onClick={() => { setActiveView('billing'); setSidebarOpen(false) }}/>
            <NavItem icon={<FileText size={18}/>} label={tr("Contrats")} active={activeView === 'contracts'} onClick={() => { setActiveView('contracts'); setSidebarOpen(false) }}/>
            {user.role === 'admin' && <>
              <NavItem icon={<ShieldCheck size={18}/>} label={tr("Équipe")} active={activeView === 'team'} onClick={() => { setActiveView('team'); setSidebarOpen(false) }}/>
              <NavItem icon={<ScrollText size={18}/>} label={tr("Journal d'audit")} active={activeView === 'audit'} onClick={() => { setActiveView('audit'); setSidebarOpen(false) }}/>
              <NavItem icon={<Building2 size={18}/>} label={tr("Agences")} active={activeView === 'branches'} onClick={() => { setActiveView('branches'); setSidebarOpen(false) }}/>
            </>}
          </>}
          <NavItem icon={<Lock size={18}/>} label={tr("Sécurité")} active={activeView === 'security'} onClick={() => { setActiveView('security'); setSidebarOpen(false) }}/>
        </nav>
        <div className="sidebar-bottom">
          <div className="service-card"><div className="service-icon"><CloudSnow size={18}/></div><div><strong>{tr("ProFix Froid")}</strong><small>{tr("Gestion de maintenance")}</small></div><span className="online-dot"/></div>
          <button className="profile-row" onClick={handleLogout}><div className="avatar">{initials(user.full_name)}</div><div className="profile-copy"><strong>{user.full_name}</strong><small>{roleLabel(user.role)}</small></div><LogOut size={16}/></button>
        </div>
      </aside>
      <main className="main-area">
        <header className="topbar">
          <button className="mobile-menu" aria-label={tr("Ouvrir le menu")} onClick={() => setSidebarOpen(true)}><Menu size={20}/></button>
          <div className="breadcrumb"><span>{tr("ProFix")}</span><span className="crumb-sep">/</span><strong>{viewLabel(activeView)}</strong></div>
          <div className="topbar-right"><ThemeToggle /><LangToggle /><span className="live-indicator"><span style={health ? undefined : { background: '#d55b58', boxShadow: '0 0 0 3px #d55b581a' }}/> {health ? tr("Système opérationnel") : tr("Serveur injoignable")}</span><div className="topbar-date">{new Intl.DateTimeFormat(locale(), { weekday: 'short', day: 'numeric', month: 'short' }).format(new Date())}</div><button className="avatar avatar-small avatar-button" title={tr("Modifier mon mot de passe")} aria-label={tr("Compte {0} : modifier mon mot de passe", [initials(user.full_name)])} onClick={() => setPasswordOpen(true)}>{initials(user.full_name)}</button></div>
        </header>
        <div className="content-wrap">
          <ErrorBoundary key={activeView} label={viewLabel(activeView)}>
          {activeView === 'dashboard' && <Dashboard user={user} />}
          {activeView === 'billing' && user.role !== 'technician' && <BillingPage />}
          {activeView === 'planning' && <PlanningPage user={user} />}
          {activeView === 'monitoring' && <MonitoringPage user={user} />}
          {activeView === 'security' && <SecurityPage user={user} onUserChange={setUser} />}
          {activeView === 'audit' && user.role === 'admin' && <AuditPage />}
          {activeView === 'customers' && <CustomersPage user={user} />}
          {activeView === 'equipment' && <EquipmentPage />}
          {activeView === 'interventions' && <InterventionsPage user={user} />}
          {activeView === 'contracts' && <ContractsPage />}
          {activeView === 'team' && <TeamPage user={user} />}
          {activeView === 'branches' && user.role === 'admin' && <BranchesPage />}
          {activeView === 'parts' && <PartsPage user={user} />}
          </ErrorBoundary>
        </div>
        <footer className="footer"><span>© {new Date().getFullYear()} {tr("ProFix Froid")}</span><span>{tr("Plateforme de gestion de maintenance · v1.0.0-rc1")}</span></footer>
      </main>
      <nav className="bottom-nav" aria-label={tr("Navigation principale")}>
        {([['dashboard', tr('Accueil'), <LayoutDashboard size={22} aria-hidden key="a"/>], ['interventions', tr('Interv.'), <Wrench size={22} aria-hidden key="b"/>], ['planning', tr('Planning'), <CalendarDays size={22} aria-hidden key="c"/>]] as [View, string, ReactNode][]).map(([v, label, icon]) => <button key={v} aria-current={activeView === v ? 'page' : undefined} onClick={() => { setActiveView(v); setSidebarOpen(false); window.scrollTo(0, 0) }}>{icon}{label}</button>)}
        <button onClick={() => setSidebarOpen(true)} aria-label={tr("Ouvrir le menu complet")}><Menu size={22} aria-hidden/>{tr("Menu")}</button>
      </nav>
      {passwordOpen && <PasswordChangeModal onClose={() => setPasswordOpen(false)} onSuccess={() => { setPasswordOpen(false); setUser(null) }}/>}
    </div>
  )
}

function NavItem({ icon, label, active, onClick }: { icon: ReactNode; label: string; active: boolean; onClick: () => void }) {
  return <button className={`nav-item ${active ? 'nav-active' : ''}`} onClick={onClick}>{icon}<span>{label}</span>{active && <span className="nav-active-mark"/>}</button>
}

/** Compteur qui monte de 0 à la valeur. Il saute l'animation si le système la refuse. */
function AnimatedNumber({ value }: { value: number }) {
  const [shown, setShown] = useState(value)
  useEffect(() => {
    const reduce = typeof window.matchMedia === 'function' && window.matchMedia('(prefers-reduced-motion: reduce)').matches
    if (reduce || !Number.isFinite(value) || value === 0) { setShown(value); return }
    let frame = 0
    const start = performance.now()
    const tick = (now: number) => {
      const p = Math.min(1, (now - start) / 700)
      setShown(Math.round(value * (1 - Math.pow(1 - p, 3))))
      if (p < 1) frame = requestAnimationFrame(tick)
    }
    frame = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(frame)
  }, [value])
  return <>{shown.toLocaleString(locale())}</>
}

const DASH_KEY = 'profix-dash-hidden'

function Dashboard({ user }: { user: User }) {
  const [summary, setSummary] = useState<DashboardSummary | null>(null)
  const [recent, setRecent] = useState<Intervention[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const load = useCallback(async () => {
    setLoading(true); setError('')
    try {
      if (user.role === 'technician') {
        const statuses: InterventionStatus[] = ['requested', 'scheduled', 'in_progress']
        const pages = await Promise.all(statuses.map(state => api<Page<Intervention>>(`/interventions?intervention_status=${state}&page=1&page_size=100`)))
        const activeWork = pages.flatMap(page => page.items).sort((a, b) => Date.parse(b.created_at) - Date.parse(a.created_at))
        setRecent(activeWork.slice(0, 6))
        setSummary({ customers_total: 0, equipment_total: 0, active_contracts: 0, open_interventions: pages.reduce((sum, page) => sum + page.total, 0), urgent_interventions: activeWork.filter(x => x.priority === 'urgent').length, scheduled_today: 0 })
      } else {
        const [stats, page] = await Promise.all([api<DashboardSummary>('/dashboard/summary'), api<Page<Intervention>>('/interventions?page=1&page_size=6')])
        setSummary(stats); setRecent(page.items)
      }
    } catch (err) { setError(err instanceof Error ? err.message : tr('Impossible de charger le tableau de bord')) } finally { setLoading(false) }
  }, [user.role])
  useEffect(() => { void load() }, [load])
  const [customizing, setCustomizing] = useState(false)
  const [hidden, setHidden] = useState<string[]>(() => {
    try { const raw = localStorage.getItem(DASH_KEY); const parsed = raw ? JSON.parse(raw) : []; return Array.isArray(parsed) ? parsed.filter((x): x is string => typeof x === 'string') : [] } catch { return [] }
  })
  const show = (id: string) => !hidden.includes(id)
  const toggleSection = (id: string) => setHidden(prev => {
    const next = prev.includes(id) ? prev.filter(x => x !== id) : [...prev, id]
    try { localStorage.setItem(DASH_KEY, JSON.stringify(next)) } catch { /* stockage indisponible */ }
    return next
  })
  const sections = [
    { id: 'metrics', label: tr("Indicateurs") },
    { id: 'billing', label: tr("Facturation") },
    { id: 'planning', label: tr("Planning du jour") },
    { id: 'monitoring', label: tr("Surveillance") },
    { id: 'recent', label: tr("Interventions récentes") },
  ]
  const metrics = user.role === 'technician' ? [
    { label: tr("Mes interventions"), value: summary?.open_interventions ?? 0, icon: <Wrench/>, tone: 'blue', hint: tr("Interventions attribuées") },
    { label: tr("Urgences"), value: summary?.urgent_interventions ?? 0, icon: <AlertCircle/>, tone: 'red', hint: tr("Priorité urgente") },
  ] : [
    { label: tr("Clients actifs"), value: summary?.customers_total ?? 0, icon: <Users/>, tone: 'blue', hint: tr("Comptes professionnels") },
    { label: tr("Équipements suivis"), value: summary?.equipment_total ?? 0, icon: <Snowflake/>, tone: 'cyan', hint: tr("Parc enregistré") },
    { label: tr("Contrats actifs"), value: summary?.active_contracts ?? 0, icon: <FileText/>, tone: 'green', hint: tr("Maintenance récurrente") },
    { label: tr("Interventions ouvertes"), value: summary?.open_interventions ?? 0, icon: <Wrench/>, tone: 'amber', hint: tr("À traiter ou planifiées") },
  ]
  const billing = user.role === 'technician' ? [] : [
    { label: tr("Facturé ce mois (TTC)"), value: money(summary?.invoiced_month), icon: <Receipt/>, tone: 'green', hint: tr("Factures émises") },
    { label: tr("Encours clients"), value: money(summary?.outstanding_total), icon: <FileText/>, tone: 'blue', hint: tr("Reste à encaisser") },
    { label: tr("Factures en retard"), value: summary?.overdue_invoices ?? 0, icon: <AlertCircle/>, tone: 'red', hint: tr("Échéance dépassée") },
    { label: tr("Pièces sous seuil"), value: summary?.low_stock_parts ?? 0, icon: <Boxes/>, tone: 'amber', hint: tr("À réapprovisionner") },
  ]
  return <>
    <div className="welcome-row"><div><div className="eyebrow">{tr("VOTRE ACTIVITÉ EN UN COUP D'ŒIL")}</div><h1>{tr("Bonjour, {0}.", [user.full_name.split(' ')[0]])}</h1><p>{tr("Voici le suivi opérationnel de votre activité aujourd'hui.")}</p></div><div className="row-actions"><Button onClick={() => setCustomizing(v => !v)} aria-expanded={customizing} aria-controls="dash-prefs"><Settings2 size={16}/> {tr("Personnaliser")}</Button><Button onClick={load}><RefreshCw size={16}/> {tr("Actualiser")}</Button></div></div>
    {customizing && <div className="dash-prefs" id="dash-prefs" role="group" aria-label={tr("Personnaliser le tableau de bord")}><div className="dash-prefs-head"><strong>{tr("Sections affichées")}</strong><Button onClick={() => { setHidden([]); try { localStorage.removeItem(DASH_KEY) } catch { /* stockage indisponible */ } }}>{tr("Tout afficher")}</Button></div><div className="dash-prefs-grid">{sections.map(s => <label key={s.id} className="check-field"><input type="checkbox" checked={show(s.id)} onChange={() => toggleSection(s.id)} /> {s.label}</label>)}</div></div>}
    {error && <div className="alert alert-error"><AlertCircle size={17}/>{error}</div>}
    {loading ? <Loading/> : <>
      {show('metrics') && <div className={`metric-grid ${user.role === 'technician' ? 'metric-grid-two' : ''}`}>{metrics.map(item => <Panel className="metric-card" key={item.label}><div className="metric-top"><span>{item.label}</span><div className={`metric-icon metric-${item.tone}`}>{item.icon}</div></div><div className="metric-value"><AnimatedNumber value={item.value}/></div><div className="metric-hint"><span className="metric-dot"/>{item.hint}</div></Panel>)}</div>}
      {show('billing') && billing.length > 0 && <div className="metric-grid">{billing.map(item => <Panel className="metric-card" key={item.label}><div className="metric-top"><span>{item.label}</span><div className={`metric-icon metric-${item.tone}`}>{item.icon}</div></div><div className="metric-value">{typeof item.value === 'number' ? <AnimatedNumber value={item.value}/> : item.value}</div><div className="metric-hint"><span className="metric-dot"/>{item.hint}</div></Panel>)}</div>}
      {user.role !== 'technician' && (show('planning') || show('monitoring')) && <div className="dashboard-lower">{show('planning') && <Panel className="schedule-panel"><div className="panel-heading"><div><h2>{tr("Planning du jour")}</h2><p>{tr("Interventions planifiées aujourd'hui")}</p></div><CalendarClock size={19}/></div><div className="schedule-highlight"><div className="schedule-number">{summary?.scheduled_today ?? 0}</div><div><strong>{tr("intervention(s)")}</strong><span>{tr("programmée(s) aujourd'hui")}</span></div></div></Panel>}{show('monitoring') && <Panel className="priority-panel"><div className="panel-heading"><div><h2>{tr("Surveillance")}</h2><p>{tr("Points nécessitant votre attention")}</p></div><Activity size={19}/></div><div className="priority-row"><div className="priority-symbol"><AlertCircle size={17}/></div><div><strong>{summary?.urgent_interventions ?? 0} {tr("urgence(s)")}</strong><span>{tr("Interventions à priorité urgente")}</span></div><span className="priority-arrow"><ArrowUpRight size={17}/></span></div><div className="priority-foot">{tr("Suivez les demandes et les délais depuis le module interventions.")}</div></Panel>}</div>}
      {show('recent') && <Panel className="recent-panel"><div className="panel-heading"><div><h2>{user.role === 'technician' ? tr("Mes interventions") : tr("Interventions récentes")}</h2><p>{tr("Dernières demandes enregistrées dans le système")}</p></div><span className="subtle-count">{recent.length} {tr("affichée(s)")}</span></div>{recent.length ? <InterventionTable rows={recent} compact/> : <Empty title={tr("Aucune intervention")} text={tr("Les demandes enregistrées apparaîtront ici.")}/>}</Panel>}
    </>}
  </>
}

function CustomersPage({ user }: { user: User }) {
  const [rows, setRows] = useState<Customer[]>([])
  const [branches, setBranches] = useState<Branch[]>([])
  const [q, setQ] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [open, setOpen] = useState(false)
  const [editing, setEditing] = useState<Customer | null>(null)
  const [saving, setSaving] = useState(false)

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const query = `q=${encodeURIComponent(q)}`
      const [inactive, active, branchData] = await Promise.all([
        fetchAll<Customer>(`/customers?${query}&active=false`),
        fetchAll<Customer>(`/customers?${query}&active=true`),
        user.role === 'admin' ? api<Branch[]>('/branches?active=true') : Promise.resolve([]),
      ])
      setRows([...active, ...inactive].sort((a, b) => a.company_name.localeCompare(b.company_name, 'fr')))
      setBranches(branchData)
      setError('')
    } catch (err) { setError(messageOf(err)) } finally { setLoading(false) }
  }, [q, user.role])
  useEffect(() => { void load() }, [load])

  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault(); setSaving(true); setError('')
    const values = Object.fromEntries(new FormData(event.currentTarget).entries())
    const payload = {
      ...values,
      email: String(values.email ?? '').trim() || null,
      notes: String(values.notes ?? '').trim() || null,
      nif: String(values.nif ?? '').trim() || null,
      rc_number: String(values.rc_number ?? '').trim() || null,
      nis: String(values.nis ?? '').trim() || null,
      tax_article: String(values.tax_article ?? '').trim() || null,
      ...(user.role === 'admin' ? { branch_id: values.branch_id ? Number(values.branch_id) : null } : {}),
      ...(editing ? { is_active: String(values.is_active) === 'true' } : {}),
    }
    try {
      if (editing) await api(`/customers/${editing.id}`, { method: 'PATCH', body: JSON.stringify(payload) })
      else await api('/customers', { method: 'POST', body: JSON.stringify(payload) })
      setOpen(false); setEditing(null); await load()
    } catch (err) { setError(messageOf(err)) } finally { setSaving(false) }
  }
  const openEdit = (customer: Customer) => { setEditing(customer); setOpen(true); setError('') }
  const toggleActive = async (customer: Customer) => {
    setError('')
    try { await api(`/customers/${customer.id}`, { method: 'PATCH', body: JSON.stringify({ is_active: !customer.is_active }) }); await load() }
    catch (err) { setError(messageOf(err)) }
  }

  return <>
    <PageTitle title={tr("Clients")} subtitle={tr("Gérez votre portefeuille de clients professionnels.")} action={<PrimaryButton onClick={() => { setEditing(null); setOpen(true) }}><Plus size={17}/> {tr("Nouveau client")}</PrimaryButton>}/>
    <Panel>
      <div className="toolbar"><SearchBox value={q} onChange={setQ} placeholder={tr("Nom, contact, téléphone...")}/><span className="table-count">{rows.length} {tr("client(s)")}</span></div>
      {error && <InlineError text={error}/>}
      {loading ? <Loading/> : rows.length ? <div className="table-wrap table-stack"><table><thead><tr><th>{tr("ENTREPRISE")}</th><th>{tr("CONTACT")}</th><th>{tr("TÉLÉPHONE")}</th><th>VILLE</th><th>{tr("STATUT")}</th><th>{tr("CRÉÉ LE")}</th><th>{tr("ACTIONS")}</th></tr></thead><tbody>{rows.map(row => <tr key={row.id}><td data-label={tr("ENTREPRISE")}><div className="primary-cell">{row.company_name}</div><div className="secondary-cell">{row.email || '—'}</div></td><td data-label={tr("CONTACT")}>{row.contact_name}</td><td data-label={tr("TÉLÉPHONE")} className="mono-cell">{row.phone}</td><td data-label="VILLE">{row.city}</td><td data-label={tr("STATUT")}><StatusPill status={row.is_active ? 'active' : 'cancelled'}/></td><td data-label={tr("CRÉÉ LE")}>{dateOnly(row.created_at)}</td><td data-label={tr("ACTIONS")}><div className="row-actions"><button className="action-link" onClick={() => openEdit(row)}>{tr("Modifier")}</button><button className="action-link" onClick={() => void toggleActive(row)}>{row.is_active ? tr("Désactiver") : tr("Réactiver")}</button></div></td></tr>)}</tbody></table></div> : <Empty title={tr("Votre portefeuille est vide")} text={tr("Ajoutez votre premier client pour commencer à suivre ses équipements et ses interventions.")} action={<PrimaryButton onClick={() => setOpen(true)}><Plus size={16}/> {tr("Ajouter un client")}</PrimaryButton>}/>}
    </Panel>
    {open && <Modal title={editing ? tr("Modifier · {0}", [editing.company_name]) : tr("Ajouter un client")} onClose={() => { setOpen(false); setEditing(null) }}><form className="form-grid" onSubmit={submit}>
      <Field label={tr("Nom de l'entreprise")}><TextInput name="company_name" required minLength={2} defaultValue={editing?.company_name ?? ''} placeholder={tr("Ex. Boucherie El Baraka")}/></Field>
      <Field label={tr("Nom du contact")}><TextInput name="contact_name" required defaultValue={editing?.contact_name ?? ''} placeholder={tr("Nom et prénom")}/></Field>
      <Field label={tr("Téléphone")}><TextInput name="phone" required type="tel" defaultValue={editing?.phone ?? ''} placeholder="0550 00 00 00"/></Field>
      <Field label={tr("E-mail (facultatif)")}><TextInput name="email" type="email" defaultValue={editing?.email ?? ''} placeholder={tr("contact@entreprise.dz")}/></Field>
      <Field label={tr("Adresse")}><TextInput name="address" required defaultValue={editing?.address ?? ''} placeholder={tr("Adresse complète")}/></Field>
      <Field label={tr("Ville / Wilaya")}><TextInput name="city" required defaultValue={editing?.city ?? ''} placeholder={tr("Alger")}/></Field>
      {user.role === 'admin' && <div className="form-span"><Field label={tr("Agence de rattachement")}><SelectInput name="branch_id" defaultValue={editing?.branch_id ? String(editing.branch_id) : ''}><option value="">{tr("Sans agence (central)")}</option>{branches.map(branch => <option key={branch.id} value={branch.id}>{branch.name} — {branch.city}</option>)}</SelectInput></Field></div>}
      <Field label={tr("NIF")} hint={tr("Obligatoire sur facture professionnelle")}><TextInput name="nif" defaultValue={editing?.nif ?? ''} maxLength={30}/></Field>
      <Field label={tr("N° Registre de commerce (RC)")}><TextInput name="rc_number" defaultValue={editing?.rc_number ?? ''} maxLength={30}/></Field>
      <Field label={tr("NIS")}><TextInput name="nis" defaultValue={editing?.nis ?? ''} maxLength={30}/></Field>
      <Field label={tr("Article d'imposition (AI)")}><TextInput name="tax_article" defaultValue={editing?.tax_article ?? ''} maxLength={30}/></Field>
      <div className="form-span"><Field label={tr("Notes")}><TextArea name="notes" rows={3} defaultValue={editing?.notes ?? ''} placeholder={tr("Informations utiles sur le client...")}/></Field></div>
      {editing && <Field label={tr("Statut")}><SelectInput name="is_active" defaultValue={String(editing.is_active)}><option value="true">{tr("Actif")}</option><option value="false">{tr("Inactif")}</option></SelectInput></Field>}
      {error && <div className="form-span"><InlineError text={error}/></div>}
      <div className="form-actions"><Button type="button" onClick={() => { setOpen(false); setEditing(null) }}>{tr("Annuler")}</Button><PrimaryButton type="submit" disabled={saving}>{saving ? tr("Enregistrement...") : editing ? tr("Enregistrer les modifications") : tr("Enregistrer le client")}</PrimaryButton></div>
    </form></Modal>}
  </>
}

function EquipmentPage() {
  const [rows, setRows] = useState<Equipment[]>([])
  const [customers, setCustomers] = useState<Customer[]>([])
  const [q, setQ] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [open, setOpen] = useState(false)
  const [editing, setEditing] = useState<Equipment | null>(null)
  const [saving, setSaving] = useState(false)
  const load = useCallback(async () => {
    setLoading(true)
    try {
      const [equipment, clients] = await Promise.all([
        fetchAll<Equipment>(`/equipment?q=${encodeURIComponent(q)}`),
        fetchAll<Customer>('/customers?active=true'),
      ])
      setRows(equipment); setCustomers(clients); setError('')
    } catch (err) { setError(messageOf(err)) } finally { setLoading(false) }
  }, [q])
  useEffect(() => { void load() }, [load])
  const customerMap = useMemo(() => new Map<number, string>(customers.map(c => [c.id, c.company_name] as const)), [customers])
  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault(); setSaving(true); setError('')
    const raw = Object.fromEntries(new FormData(event.currentTarget).entries())
    const payload = {
      ...raw,
      customer_id: Number(raw.customer_id),
      installation_date: raw.installation_date || null,
      next_maintenance_at: raw.next_maintenance_at ? new Date(String(raw.next_maintenance_at)).toISOString() : null,
      brand: raw.brand || null, model: raw.model || null, serial_number: raw.serial_number || null, location: raw.location || null,
      temp_min_c: String(raw.temp_min_c || '').replace(',', '.') || null, temp_max_c: String(raw.temp_max_c || '').replace(',', '.') || null,
    }
    try {
      if (editing) await api(`/equipment/${editing.id}`, { method: 'PATCH', body: JSON.stringify(payload) })
      else await api('/equipment', { method: 'POST', body: JSON.stringify(payload) })
      setOpen(false); setEditing(null); await load()
    } catch (err) { setError(messageOf(err)) } finally { setSaving(false) }
  }
  const openEdit = (item: Equipment) => { setEditing(item); setOpen(true); setError('') }
  return <>
    <PageTitle title={tr("Équipements")} subtitle={tr("Centralisez le parc frigorifique de vos clients.")} action={<PrimaryButton onClick={() => { setEditing(null); setOpen(true) }} disabled={!customers.length}><Plus size={17}/> {tr("Ajouter un équipement")}</PrimaryButton>}/>
    <Panel><div className="toolbar"><SearchBox value={q} onChange={setQ} placeholder={tr("Nom, catégorie, marque, série...")}/><span className="table-count">{rows.length} {tr("équipement(s)")}</span></div>{error && <InlineError text={error}/>}
      {loading ? <Loading/> : rows.length ? <div className="table-wrap table-stack"><table><thead><tr><th>{tr("ÉQUIPEMENT")}</th><th>{tr("CLIENT")}</th><th>{tr("CATÉGORIE")}</th><th>{tr("EMPLACEMENT")}</th><th>{tr("PROCHAINE MAINTENANCE")}</th><th>{tr("ÉTAT")}</th><th>{tr("ACTIONS")}</th></tr></thead><tbody>{rows.map(row => <tr key={row.id}><td data-label={tr("ÉQUIPEMENT")}><div className="primary-cell">{row.label}</div><div className="secondary-cell">{[row.brand, row.model, row.serial_number].filter(Boolean).join(' · ') || tr("Références non renseignées")}</div></td><td data-label={tr("CLIENT")}>{customerMap.get(row.customer_id) || tr("Client #{0}", [row.customer_id])}</td><td data-label={tr("CATÉGORIE")}>{row.category}</td><td data-label={tr("EMPLACEMENT")}>{row.location || '—'}</td><td data-label={tr("PROCHAINE MAINTENANCE")}>{dateOnly(row.next_maintenance_at)}</td><td data-label={tr("ÉTAT")}><StatusPill status={row.status}/></td><td data-label={tr("ACTIONS")}><button className="action-link" onClick={() => openEdit(row)}>{tr("Modifier")}</button></td></tr>)}</tbody></table></div> : <Empty title={tr("Aucun équipement enregistré")} text={tr("Ajoutez les chambres froides, vitrines, congélateurs et climatiseurs de vos clients.")} action={<PrimaryButton disabled={!customers.length} onClick={() => setOpen(true)}><Plus size={16}/> {tr("Ajouter un équipement")}</PrimaryButton>}/>}</Panel>
    {open && <Modal title={editing ? tr("Modifier · {0}", [editing.label]) : tr("Ajouter un équipement")} onClose={() => { setOpen(false); setEditing(null) }}><form className="form-grid" onSubmit={submit}>
      <div className="form-span"><Field label={tr("Client")}><SelectInput name="customer_id" required defaultValue={editing ? String(editing.customer_id) : ''}><option value="" disabled>{tr("Sélectionner un client")}</option>{customers.map(c => <option value={c.id} key={c.id}>{c.company_name}</option>)}</SelectInput></Field></div>
      <Field label={tr("Nom de l'équipement")}><TextInput name="label" required defaultValue={editing?.label ?? ''} placeholder={tr("Chambre froide positive")}/></Field>
      <Field label={tr("Catégorie")}><SelectInput name="category" required defaultValue={editing?.category ?? ''}><option value="" disabled>{tr("Choisir une catégorie")}</option><option>{tr("Chambre froide")}</option><option>{tr("Vitrine réfrigérée")}</option><option>{tr("Congélateur")}</option><option>{tr("Climatiseur")}</option><option>{tr("Groupe frigorifique")}</option><option>{tr("Autre")}</option></SelectInput></Field>
      <Field label={tr("Marque")}><TextInput name="brand" defaultValue={editing?.brand ?? ''} placeholder={tr("Marque")}/></Field><Field label={tr("Modèle")}><TextInput name="model" defaultValue={editing?.model ?? ''} placeholder={tr("Modèle")}/></Field>
      <Field label={tr("N° de série")}><TextInput name="serial_number" defaultValue={editing?.serial_number ?? ''} placeholder={tr("Numéro de série")}/></Field><Field label={tr("Emplacement")}><TextInput name="location" defaultValue={editing?.location ?? ''} placeholder={tr("Cuisine, réserve...")}/></Field>
      <Field label={tr("Date d'installation")}><TextInput name="installation_date" type="date" defaultValue={editing?.installation_date ?? ''}/></Field><Field label={tr("Prochaine maintenance")}><TextInput name="next_maintenance_at" type="datetime-local" defaultValue={toDateTimeLocal(editing?.next_maintenance_at)}/></Field>
      <Field label={tr("Température minimale admise (°C)")} hint={tr("Facultatif. Active la surveillance avec le maximum.")}><TextInput name="temp_min_c" inputMode="decimal" defaultValue={editing?.temp_min_c ?? ''} placeholder="-22" pattern="-?[0-9]+([.,][0-9])?"/></Field><Field label={tr("Température maximale admise (°C)")} hint={tr("Au-dessus, une intervention urgente est créée.")}><TextInput name="temp_max_c" inputMode="decimal" defaultValue={editing?.temp_max_c ?? ''} placeholder="-15" pattern="-?[0-9]+([.,][0-9])?"/></Field>
      {editing && <Field label={tr("État")}><SelectInput name="status" defaultValue={editing.status}><option value="active">{tr("Actif")}</option><option value="out_of_service">{tr("Hors service")}</option><option value="retired">{tr("Retiré")}</option></SelectInput></Field>}
      {error && <div className="form-span"><InlineError text={error}/></div>}
      <div className="form-actions"><Button type="button" onClick={() => { setOpen(false); setEditing(null) }}>{tr("Annuler")}</Button><PrimaryButton type="submit" disabled={saving}>{saving ? tr("Enregistrement...") : editing ? tr("Enregistrer les modifications") : tr("Enregistrer")}</PrimaryButton></div>
    </form></Modal>}
  </>
}

function InterventionsPage({ user }: { user: User }) {
  const [rows, setRows] = useState<Intervention[]>([]); const [customers, setCustomers] = useState<Customer[]>([]); const [equipment, setEquipment] = useState<Equipment[]>([]); const [team, setTeam] = useState<User[]>([]); const [q, setQ] = useState(''); const [loading, setLoading] = useState(true); const [error, setError] = useState(''); const [open, setOpen] = useState(false); const [saving, setSaving] = useState(false); const [filter, setFilter] = useState(''); const [completionTarget, setCompletionTarget] = useState<Intervention | null>(null); const [completing, setCompleting] = useState(false); const [operationsTarget, setOperationsTarget] = useState<Intervention | null>(null); const [page, setPage] = useState(1); const [pages, setPages] = useState(1); const [notice, setNotice] = useState('')
  const canManage = user.role !== 'technician'
  const load = useCallback(async () => { setLoading(true); try { const qs = new URLSearchParams({ page: String(page), page_size: '25' }); if (q) qs.set('q', q); if (filter) qs.set('intervention_status', filter); const data = await api<Page<Intervention>>(`/interventions?${qs}`); setRows(data.items); setPages(data.pages); if (canManage) { const [clients, devices, users] = await Promise.all([fetchAll<Customer>('/customers?active=true'), fetchAll<Equipment>('/equipment'), api<User[]>('/users?role=technician&active=true')]); setCustomers(clients); setEquipment(devices); setTeam(users) } setError('') } catch (err) { setError(messageOf(err)) } finally { setLoading(false) } }, [q, filter, canManage, page])
  useEffect(() => { setPage(1) }, [q, filter])
  useEffect(() => { void load() }, [load])
  const invoiceFor = async (row: Intervention) => {
    setError(''); setNotice('')
    try { await api(`/interventions/${row.id}/invoice`, { method: 'POST', body: JSON.stringify({}) }); setNotice(tr('Brouillon de facture créé pour {0} — ouvrez Facturation pour le vérifier et l’émettre.', [row.reference])) }
    catch (err) { setError(messageOf(err)) }
  }
  const customerMap = useMemo(() => new Map<number, string>(customers.map(c => [c.id, c.company_name] as const)), [customers])
  const submit = async (event: FormEvent<HTMLFormElement>) => { event.preventDefault(); setSaving(true); setError(''); const raw = Object.fromEntries(new FormData(event.currentTarget).entries()); const payload = { ...raw, customer_id: Number(raw.customer_id), equipment_id: raw.equipment_id ? Number(raw.equipment_id) : null, assigned_to_user_id: raw.assigned_to_user_id ? Number(raw.assigned_to_user_id) : null, scheduled_at: raw.scheduled_at ? new Date(String(raw.scheduled_at)).toISOString() : null }; try { await api('/interventions', { method: 'POST', body: JSON.stringify(payload) }); setOpen(false); await load() } catch (err) { setError(messageOf(err)) } finally { setSaving(false) } }
  const changeStatus = async (row: Intervention, next: InterventionStatus) => {
    if (next === 'completed') { setCompletionTarget(row); return }
    try { await api(`/interventions/${row.id}/status`, { method: 'PATCH', body: JSON.stringify({ status: next }) }); await load() } catch (err) { setError(messageOf(err)) }
  }
  const submitCompletion = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    if (!completionTarget) return
    setCompleting(true); setError('')
    const form = new FormData(event.currentTarget)
    const diagnosis = String(form.get('diagnosis') || '').trim()
    const workPerformed = String(form.get('work_performed') || '').trim()
    const rawAmount = String(form.get('amount') || '').trim()
    try {
      await api(`/interventions/${completionTarget.id}/complete`, { method: 'POST', body: JSON.stringify({ diagnosis, work_performed: workPerformed, amount: rawAmount ? Number(rawAmount) : null, note: tr('Compte rendu technique enregistré.') }) })
      setCompletionTarget(null); await load()
    } catch (err) { setError(messageOf(err)) } finally { setCompleting(false) }
  }
  return <>
    <PageTitle title={tr("Interventions")} subtitle={tr("Planifiez, attribuez et suivez les interventions techniques.")} action={canManage ? <PrimaryButton onClick={() => setOpen(true)} disabled={!customers.length}><Plus size={17}/> {tr("Nouvelle intervention")}</PrimaryButton> : undefined}/>
    <Panel><div className="toolbar toolbar-wrap"><SearchBox value={q} onChange={setQ} placeholder={tr("Référence ou objet...")}/><div className="toolbar-right"><SelectInput aria-label={tr("Filtrer par statut")} value={filter} onChange={e => setFilter(e.target.value)}><option value="">{tr("Tous les statuts")}</option><option value="requested">{tr("Demandées")}</option><option value="scheduled">{tr("Planifiées")}</option><option value="in_progress">{tr("En cours")}</option><option value="completed">{tr("Terminées")}</option><option value="cancelled">{tr("Annulées")}</option></SelectInput><span className="table-count">{rows.length} {tr("résultat(s)")}</span></div></div>{error && <InlineError text={error}/>}{notice && <div className="inline-error alert-ok" role="status">{notice}</div>}{loading ? <Loading/> : rows.length ? <InterventionTable rows={rows} customerMap={customerMap} onChangeStatus={changeStatus} onOpenOperations={setOperationsTarget} onInvoice={canManage ? invoiceFor : undefined} technician={user.role === 'technician'}/> : <Empty title={tr("Aucune intervention")} text={tr("Les demandes de maintenance apparaîtront ici.")} action={canManage ? <PrimaryButton onClick={() => setOpen(true)}><Plus size={16}/> {tr("Créer une intervention")}</PrimaryButton> : undefined}/>}{pages > 1 && <div className="pager"><Button disabled={page <= 1} onClick={() => setPage(page - 1)}>{tr("Précédent")}</Button><span>{tr("Page")} {page} / {pages}</span><Button disabled={page >= pages} onClick={() => setPage(page + 1)}>{tr("Suivant")}</Button></div>}</Panel>
    {open && <Modal title={tr("Créer une intervention")} onClose={() => setOpen(false)}><form className="form-grid" onSubmit={submit}><div className="form-span"><Field label={tr("Client")}><SelectInput name="customer_id" required defaultValue=""><option value="" disabled>{tr("Sélectionner un client")}</option>{customers.map(c => <option key={c.id} value={c.id}>{c.company_name}</option>)}</SelectInput></Field></div><div className="form-span"><Field label={tr("Équipement (facultatif)")}><SelectInput name="equipment_id" defaultValue=""><option value="">{tr("Non précisé")}</option>{equipment.map(e => <option key={e.id} value={e.id}>{e.label} — {customerMap.get(e.customer_id) || `#${e.customer_id}`}</option>)}</SelectInput></Field></div><div className="form-span"><Field label={tr("Objet de l'intervention")}><TextInput name="title" required minLength={3} placeholder={tr("Ex. Chambre froide ne descend plus en température")}/></Field></div><div className="form-span"><Field label={tr("Description")}><TextArea name="description" rows={3} placeholder={tr("Symptômes, contexte, informations communiquées...")}/></Field></div><Field label={tr("Priorité")}><SelectInput name="priority" defaultValue="normal"><option value="low">{tr("Faible")}</option><option value="normal">{tr("Normale")}</option><option value="high">{tr("Élevée")}</option><option value="urgent">{tr("Urgente")}</option></SelectInput></Field><Field label={tr("Technicien")}><SelectInput name="assigned_to_user_id" defaultValue="" required><option value="">{tr("Non attribué")}</option>{team.map(t => <option key={t.id} value={t.id}>{t.full_name}</option>)}</SelectInput></Field><div className="form-span"><Field label={tr("Date prévue")}><TextInput name="scheduled_at" type="datetime-local" required/></Field></div>{error && <div className="form-span"><InlineError text={error}/></div>}<div className="form-actions"><Button type="button" onClick={() => setOpen(false)}>{tr("Annuler")}</Button><PrimaryButton type="submit" disabled={saving}>{saving ? tr("Création...") : tr("Créer la demande")}</PrimaryButton></div></form></Modal>}
    {operationsTarget && <InterventionOperationsModal row={operationsTarget} onClose={() => setOperationsTarget(null)} onChanged={load}/>}
    {completionTarget && <Modal title={tr("Clôturer l'intervention")} onClose={() => setCompletionTarget(null)}><div className="completion-intro"><span className="mono-cell">{completionTarget.reference}</span><strong>{completionTarget.title}</strong><p>{tr("Le compte rendu technique est obligatoire pour clôturer cette intervention.")}</p></div><form className="form-grid" onSubmit={submitCompletion}><div className="form-span"><Field label={tr("Diagnostic réalisé")}><TextArea name="diagnosis" rows={3} required minLength={3} placeholder={tr("Cause identifiée, contrôles effectués...")}/></Field></div><div className="form-span"><Field label={tr("Travail effectué")}><TextArea name="work_performed" rows={3} required minLength={3} placeholder={tr("Actions, pièces remplacées, essais et résultat...")}/></Field></div><div className="form-span"><Field label={tr("Montant de l'intervention (DA) — facultatif")}><TextInput name="amount" type="number" min="0" step="0.01" placeholder="0"/></Field></div>{error && <div className="form-span"><InlineError text={error}/></div>}<div className="form-actions"><Button type="button" onClick={() => setCompletionTarget(null)}>{tr("Annuler")}</Button><PrimaryButton type="submit" disabled={completing}>{completing ? tr("Clôture...") : tr("Enregistrer et clôturer")}</PrimaryButton></div></form></Modal>}
  </>
}

function InterventionTable({ rows, customerMap, onChangeStatus, onOpenOperations, onInvoice, technician = false, compact = false }: { rows: Intervention[]; customerMap?: Map<number, string>; onChangeStatus?: (row: Intervention, status: InterventionStatus) => void; onOpenOperations?: (row: Intervention) => void; onInvoice?: (row: Intervention) => void; technician?: boolean; compact?: boolean }) {
  return <>
    <div className="table-wrap has-cards"><table><thead><tr><th>{tr("Référence")}</th><th>{tr("Intervention")}</th>{!technician && <th>{tr("Client")}</th>}<th>{tr("Priorité")}</th><th>{tr("Statut")}</th><th>{tr("Date prévue")}</th>{!compact && <th>{tr("Action")}</th>}</tr></thead><tbody>{rows.map(row => <tr key={row.id}><td className="mono-cell">{row.reference}</td><td><div className="primary-cell">{row.title}{row.auto_source && <span className="pill pill-overdue" style={{ marginInlineStart: 8 }}>{tr("Alerte auto")}</span>}</div><div className="secondary-cell">{row.description || tr("Aucune description")}</div></td>{!technician && <td>{customerMap?.get(row.customer_id) || tr("Client #{0}", [row.customer_id])}</td>}<td><span className={`priority-label priority-${row.priority}`}>{statusLabel(row.priority)}</span></td><td><StatusPill status={row.status}/></td><td>{dateTime(row.scheduled_at)}</td>{!compact && <td><div className="row-actions">{onChangeStatus && <StatusAction row={row} onChange={onChangeStatus}/>}{onOpenOperations && <button className="action-link" onClick={() => onOpenOperations(row)}>{tr("Fichiers & pièces")}</button>}{row.status === 'completed' && onInvoice && <button className="action-link" onClick={() => onInvoice(row)}>{tr("Facturer")}</button>}{row.status === 'completed' && <a className="action-link" href={`/api/v1/interventions/${row.id}/report.pdf`} target="_blank" rel="noreferrer">{tr("Rapport PDF ↗")}</a>}</div></td>}</tr>)}</tbody></table></div>
    <div className="cards-list">{rows.map(row => <InterventionCard key={row.id} row={row} client={technician ? undefined : customerMap?.get(row.customer_id)} compact={compact} onChangeStatus={onChangeStatus} onOpenOperations={onOpenOperations} onInvoice={onInvoice}/>)}</div>
  </>
}

function InterventionCard({ row, client, compact, onChangeStatus, onOpenOperations, onInvoice }: { row: Intervention; client?: string; compact: boolean; onChangeStatus?: (row: Intervention, status: InterventionStatus) => void; onOpenOperations?: (row: Intervention) => void; onInvoice?: (row: Intervention) => void }) {
  const next: Partial<Record<InterventionStatus, InterventionStatus>> = { requested: 'scheduled', scheduled: 'in_progress', in_progress: 'completed' }
  const label: Partial<Record<InterventionStatus, string>> = { requested: tr('Planifier'), scheduled: tr('Démarrer l’intervention'), in_progress: tr('Terminer et rédiger le compte rendu') }
  const nextStatus = next[row.status]
  const blocked = row.status === 'requested' && (!row.assigned_to_user_id || !row.scheduled_at)
  const tone = row.status === 'completed' ? 'is-done' : row.priority === 'urgent' ? 'is-urgent' : row.priority === 'high' ? 'is-high' : ''
  return <article className={`int-card ${tone}`} aria-label={row.title}>
    <div className="int-card-head"><span className="mono-cell">{row.reference}</span><StatusPill status={row.status}/></div>
    <h2 className="int-title">{row.title}</h2>{row.auto_source && <span className="pill pill-overdue" style={{ justifySelf: 'start' }}>{tr("Alerte automatique")}</span>}
    {row.description && <p>{row.description}</p>}
    <div className="int-card-meta">{client && <span><Users size={17} aria-hidden/>{client}</span>}<span><CalendarClock size={17} aria-hidden/>{dateTime(row.scheduled_at)}</span><span className={`priority-label priority-${row.priority}`}>{statusLabel(row.priority)}</span></div>
    {!compact && <div className="int-card-actions">
      {onChangeStatus && nextStatus && !blocked && <button className="btn btn-primary btn-big" onClick={() => onChangeStatus(row, nextStatus)}>{label[row.status]}</button>}
      {blocked && <div className="secondary-cell">{tr("Affectation et date requises avant de planifier.")}</div>}
      <div className="btn-row">
        {onOpenOperations && <button className="btn" onClick={() => onOpenOperations(row)}><Paperclip size={17} aria-hidden/> {tr("Fichiers & pièces")}</button>}
        {row.status === 'completed' && onInvoice && <button className="btn" onClick={() => onInvoice(row)}>{tr("Facturer")}</button>}
        {row.status === 'completed' && <a className="btn" href={`/api/v1/interventions/${row.id}/report.pdf`} target="_blank" rel="noreferrer"><Download size={17} aria-hidden/> {tr("Rapport PDF")}</a>}
      </div>
    </div>}
  </article>
}

function StatusAction({ row, onChange }: { row: Intervention; onChange: (row: Intervention, status: InterventionStatus) => void }) {
  const next: Partial<Record<InterventionStatus, InterventionStatus>> = { requested: 'scheduled', scheduled: 'in_progress', in_progress: 'completed' }
  const label: Partial<Record<InterventionStatus, string>> = { requested: tr('Planifier'), scheduled: tr('Démarrer'), in_progress: tr('Terminer') }
  const nextStatus = next[row.status]
  if (!nextStatus) return <span className="secondary-cell">—</span>
  if (row.status === 'requested' && (!row.assigned_to_user_id || !row.scheduled_at)) return <span className="secondary-cell">{tr("Affectation + date requises")}</span>
  return <button className="action-link" onClick={() => onChange(row, nextStatus)}>{label[row.status]} <span>→</span></button>
}

function ContractsPage() {
  const [rows, setRows] = useState<Contract[]>([])
  const [customers, setCustomers] = useState<Customer[]>([])
  const [equipment, setEquipment] = useState<Equipment[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [open, setOpen] = useState(false)
  const [saving, setSaving] = useState(false)
  const [editingContract, setEditingContract] = useState<Contract | null>(null)
  const [selectedContract, setSelectedContract] = useState<Contract | null>(null)
  const [selectedIds, setSelectedIds] = useState<number[]>([])
  const load = useCallback(async () => {
    setLoading(true)
    try {
      const [contracts, clients, devices] = await Promise.all([
        fetchAll<Contract>('/contracts'),
        fetchAll<Customer>('/customers?active=true'),
        fetchAll<Equipment>('/equipment'),
      ])
      setRows(contracts); setCustomers(clients); setEquipment(devices); setError('')
    } catch (err) { setError(messageOf(err)) } finally { setLoading(false) }
  }, [])
  useEffect(() => { void load() }, [load])
  const customerMap = useMemo(() => new Map<number, string>(customers.map(c => [c.id, c.company_name] as const)), [customers])
  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault(); setSaving(true); setError('')
    const raw = Object.fromEntries(new FormData(event.currentTarget).entries())
    const payload = {
      ...raw,
      ...(editingContract ? {} : { customer_id: Number(raw.customer_id), reference: String(raw.reference).trim() }),
      monthly_fee: Number(raw.monthly_fee), visit_frequency_months: Number(raw.visit_frequency_months),
      terms: String(raw.terms ?? '').trim() || null,
    }
    try {
      if (editingContract) await api(`/contracts/${editingContract.id}`, { method: 'PATCH', body: JSON.stringify(payload) })
      else await api('/contracts', { method: 'POST', body: JSON.stringify(payload) })
      setOpen(false); setEditingContract(null); await load()
    } catch (err) { setError(messageOf(err)) } finally { setSaving(false) }
  }
  const openCoverage = async (contract: Contract) => { setError(''); try { const ids = await api<number[]>(`/contracts/${contract.id}/equipment`); setSelectedIds(ids); setSelectedContract(contract) } catch (err) { setError(messageOf(err)) } }
  const saveCoverage = async () => { if (!selectedContract) return; setSaving(true); setError(''); try { await api(`/contracts/${selectedContract.id}/equipment`, { method: 'PUT', body: JSON.stringify({ equipment_ids: selectedIds }) }); setSelectedContract(null); setNotice(tr('Parc couvert du contrat mis à jour.')) } catch (err) { setError(messageOf(err)) } finally { setSaving(false) } }
  const generateVisits = async (contract: Contract) => { setError(''); setNotice(''); try { const created = await api<Intervention[]>(`/contracts/${contract.id}/generate-maintenance?months_ahead=3`, { method: 'POST' }); setNotice(tr('{0} visite(s) préventive(s) créée(s). Les demandes sont disponibles dans Interventions pour planification.', [created.length])) } catch (err) { setError(messageOf(err)) } }
  const openEdit = (contract: Contract) => { setEditingContract(contract); setOpen(true); setError('') }
  return <>
    <PageTitle title={tr("Contrats")} subtitle={tr("Suivez les engagements, le parc couvert et les visites préventives.")} action={<PrimaryButton onClick={() => { setEditingContract(null); setOpen(true) }} disabled={!customers.length}><Plus size={17}/> {tr("Nouveau contrat")}</PrimaryButton>}/>
    {error && <InlineError text={error}/>}{notice && <div className="alert alert-success">{notice}</div>}
    <Panel><div className="toolbar"><span className="table-count">{rows.length} {tr("contrat(s)")}</span></div>{loading ? <Loading/> : rows.length ? <div className="table-wrap table-stack"><table><thead><tr><th>{tr("RÉFÉRENCE")}</th><th>{tr("CLIENT")}</th><th>OFFRE</th><th>{tr("ABONNEMENT")}</th><th>{tr("PÉRIODE")}</th><th>{tr("STATUT")}</th><th>{tr("ACTIONS")}</th></tr></thead><tbody>{rows.map(row => <tr key={row.id}><td data-label={tr("RÉFÉRENCE")} className="mono-cell">{row.reference}</td><td data-label={tr("CLIENT")}>{customerMap.get(row.customer_id) || tr("Client #{0}", [row.customer_id])}</td><td data-label="OFFRE"><div className="primary-cell">{row.plan_name}</div><div className="secondary-cell">{tr("Visite tous les {0} mois", [row.visit_frequency_months])}</div></td><td data-label={tr("ABONNEMENT")} className="money-cell">{money(row.monthly_fee)}<small>{tr("/ mois")}</small></td><td data-label={tr("PÉRIODE")}>{dateOnly(row.start_date)} – {dateOnly(row.end_date)}</td><td data-label={tr("STATUT")}><StatusPill status={row.status}/></td><td data-label={tr("ACTIONS")}><div className="row-actions"><button className="action-link" onClick={() => openEdit(row)}>{tr("Modifier")}</button><button className="action-link" onClick={() => void openCoverage(row)}>{tr("Équipements")}</button>{row.status === 'active' && <button className="action-link" onClick={() => void generateVisits(row)}>{tr("Générer visites")}</button>}</div></td></tr>)}</tbody></table></div> : <Empty title={tr("Aucun contrat créé")} text={tr("Créez un contrat pour structurer vos prestations récurrentes.")} action={<PrimaryButton onClick={() => setOpen(true)}><Plus size={16}/> {tr("Créer un contrat")}</PrimaryButton>}/>}</Panel>
    {open && <Modal title={editingContract ? tr("Modifier · {0}", [editingContract.reference]) : tr("Créer un contrat")} onClose={() => { setOpen(false); setEditingContract(null) }}><form className="form-grid" onSubmit={submit}>
      {!editingContract && <><div className="form-span"><Field label={tr("Client")}><SelectInput name="customer_id" required defaultValue=""><option value="" disabled>{tr("Sélectionner un client")}</option>{customers.filter(c => c.is_active).map(c => <option key={c.id} value={c.id}>{c.company_name}</option>)}</SelectInput></Field></div><Field label={tr("Référence")}><TextInput name="reference" required placeholder={tr("PF-CTR-2026-001")}/></Field></>}
      <Field label={tr("Nom de l'offre")}><SelectInput name="plan_name" defaultValue={editingContract?.plan_name ?? 'Business'}><option>{tr("Basic")}</option><option>{tr("Business")}</option><option>{tr("Premium")}</option><option>{tr("Sur mesure")}</option></SelectInput></Field>
      <Field label={tr("Date de début")}><TextInput name="start_date" type="date" required defaultValue={editingContract?.start_date ?? ''}/></Field>
      <Field label={tr("Date de fin")}><TextInput name="end_date" type="date" required defaultValue={editingContract?.end_date ?? ''}/></Field>
      <Field label={tr("Redevance mensuelle HT (DA)")}><TextInput name="monthly_fee" type="number" min="1" step="0.01" required defaultValue={editingContract?.monthly_fee ?? '15000'} placeholder="15000"/></Field>
      <Field label={tr("Fréquence des visites (mois)")}><SelectInput name="visit_frequency_months" defaultValue={String(editingContract?.visit_frequency_months ?? 3)}><option value="1">{tr("1 mois")}</option><option value="2">{tr("2 mois")}</option><option value="3">{tr("3 mois")}</option><option value="6">{tr("6 mois")}</option><option value="12">{tr("12 mois")}</option></SelectInput></Field>
      <Field label={tr("Statut")}><SelectInput name="status" defaultValue={editingContract?.status ?? 'draft'}><option value="draft">{tr("Brouillon")}</option><option value="active">{tr("Actif")}</option><option value="paused">{tr("En pause")}</option><option value="expired">{tr("Expiré")}</option><option value="cancelled">{tr("Annulé")}</option></SelectInput></Field>
      <div className="form-span"><Field label={tr("Conditions et périmètre")}><TextArea name="terms" rows={3} defaultValue={editingContract?.terms ?? ''} placeholder={tr("Équipements couverts, horaires, exclusions, délais convenus...")}/></Field></div>
      {error && <div className="form-span"><InlineError text={error}/></div>}
      <div className="form-actions"><Button type="button" onClick={() => { setOpen(false); setEditingContract(null) }}>{tr("Annuler")}</Button><PrimaryButton type="submit" disabled={saving}>{saving ? tr("Enregistrement...") : editingContract ? tr("Enregistrer") : tr("Créer le contrat")}</PrimaryButton></div>
    </form></Modal>}
    {selectedContract && <Modal title={tr("Équipements couverts · {0}", [selectedContract.reference])} onClose={() => setSelectedContract(null)}><div className="form-grid"><div className="form-span"><Field label={tr("Sélectionner les équipements du client")} hint={tr("Maintenez Ctrl (Windows) ou Cmd (Mac) pour sélectionner plusieurs équipements.")}><SelectInput multiple size={Math.min(8, Math.max(3, equipment.filter(item => item.customer_id === selectedContract.customer_id).length))} value={selectedIds.map(String)} onChange={event => setSelectedIds(Array.from(event.currentTarget.selectedOptions, option => Number(option.value)))}>{equipment.filter(item => item.customer_id === selectedContract.customer_id).map(item => <option key={item.id} value={item.id}>{item.label} · {item.category} · {item.serial_number || tr("Sans N° de série")}</option>)}</SelectInput></Field></div><div className="form-actions"><Button type="button" onClick={() => setSelectedContract(null)}>{tr("Annuler")}</Button><PrimaryButton onClick={saveCoverage} disabled={saving}>{saving ? tr("Enregistrement...") : tr("Enregistrer les équipements")}</PrimaryButton></div></div></Modal>}
  </>
}

function TeamPage({ user }: { user: User }) {
  const [rows, setRows] = useState<User[]>([])
  const [branches, setBranches] = useState<Branch[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [open, setOpen] = useState(false)
  const [saving, setSaving] = useState(false)
  const load = useCallback(async () => {
    setLoading(true)
    try {
      const [activeUsers, inactiveUsers, branchData] = await Promise.all([
        api<User[]>('/users?active=true'), api<User[]>('/users?active=false'), api<Branch[]>('/branches'),
      ])
      setRows([...activeUsers, ...inactiveUsers].sort((a, b) => a.full_name.localeCompare(b.full_name, 'fr')))
      setBranches(branchData); setError('')
    } catch (err) { setError(messageOf(err)) } finally { setLoading(false) }
  }, [])
  useEffect(() => { void load() }, [load])
  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault(); setSaving(true); setError('')
    const raw = Object.fromEntries(new FormData(event.currentTarget).entries())
    const role = String(raw.role)
    if (role !== 'admin' && !raw.branch_id) { setError(tr('Une agence est obligatoire pour un gestionnaire ou un technicien.')); setSaving(false); return }
    const payload = { ...raw, branch_id: raw.branch_id ? Number(raw.branch_id) : null }
    try { await api('/users', { method: 'POST', body: JSON.stringify(payload) }); setOpen(false); await load() }
    catch (err) { setError(messageOf(err)) } finally { setSaving(false) }
  }
  const toggleActive = async (target: User) => {
    setError('')
    try { await api(`/users/${target.id}`, { method: 'PATCH', body: JSON.stringify({ is_active: !target.is_active }) }); await load() }
    catch (err) { setError(messageOf(err)) }
  }
  const branchMap = new Map(branches.map(branch => [branch.id, `${branch.name} · ${branch.city}`]))
  return <>
    <PageTitle title={tr("Équipe")} subtitle={tr("Gérez les accès, les rôles et le rattachement aux agences.")} action={<PrimaryButton onClick={() => setOpen(true)} disabled={!branches.some(branch => branch.is_active)}><Plus size={17}/> {tr("Ajouter un utilisateur")}</PrimaryButton>}/>
    <Panel>{error && <InlineError text={error}/>}{loading ? <Loading/> : <div className="table-wrap table-stack"><table><thead><tr><th>{tr("COLLABORATEUR")}</th><th>{tr("ADRESSE E-MAIL")}</th><th>{tr("RÔLE")}</th><th>{tr("AGENCE")}</th><th>{tr("STATUT")}</th><th>{tr("CRÉÉ LE")}</th><th>{tr("ACTION")}</th></tr></thead><tbody>{rows.map(row => <tr key={row.id}><td data-label={tr("COLLABORATEUR")}><div className="person-cell"><div className="avatar avatar-table">{initials(row.full_name)}</div><strong>{row.full_name}</strong></div></td><td data-label={tr("ADRESSE E-MAIL")}>{row.email}</td><td data-label={tr("RÔLE")}>{roleLabel(row.role)}</td><td data-label={tr("AGENCE")}>{row.branch_id ? branchMap.get(row.branch_id) || tr("Agence #{0}", [row.branch_id]) : tr("Direction générale")}</td><td data-label={tr("STATUT")}><StatusPill status={row.is_active ? 'active' : 'cancelled'}/></td><td data-label={tr("CRÉÉ LE")}>{dateOnly(row.created_at)}</td><td data-label={tr("ACTION")}><button className="action-link" disabled={row.id === user.id} onClick={() => void toggleActive(row)}>{row.is_active ? tr("Désactiver") : tr("Réactiver")}</button></td></tr>)}</tbody></table></div>}</Panel>
    {open && <Modal title={tr("Ajouter un membre")} onClose={() => setOpen(false)}><form className="form-grid" onSubmit={submit}>
      <div className="form-span"><Field label={tr("Nom complet")}><TextInput name="full_name" required minLength={2}/></Field></div>
      <div className="form-span"><Field label={tr("Adresse e-mail")}><TextInput name="email" type="email" required/></Field></div>
      <div className="form-span"><Field label={tr("Mot de passe initial")} hint={tr("12 caractères minimum. Transmettez-le de manière sécurisée.")}><TextInput name="password" type="password" minLength={12} required/></Field></div>
      <Field label={tr("Rôle")}><SelectInput name="role" defaultValue="technician"><option value="technician">{tr("Technicien")}</option><option value="manager">{tr("Gestionnaire")}</option><option value="admin">{tr("Administrateur")}</option></SelectInput></Field>
      <Field label={tr("Agence")}><SelectInput name="branch_id" defaultValue=""><option value="">{tr("Direction générale (administrateur uniquement)")}</option>{branches.filter(branch => branch.is_active).map(branch => <option key={branch.id} value={branch.id}>{branch.name} — {branch.city}</option>)}</SelectInput></Field>
      {error && <div className="form-span"><InlineError text={error}/></div>}
      <div className="form-actions"><Button type="button" onClick={() => setOpen(false)}>{tr("Annuler")}</Button><PrimaryButton type="submit" disabled={saving}>{saving ? tr("Création...") : tr("Créer le compte")}</PrimaryButton></div>
    </form></Modal>}
  </>
}

function BranchesPage() {
  const [rows, setRows] = useState<Branch[]>([]); const [loading, setLoading] = useState(true); const [error, setError] = useState(''); const [open, setOpen] = useState(false); const [saving, setSaving] = useState(false)
  const load = useCallback(async () => { setLoading(true); try { setRows(await api<Branch[]>('/branches')); setError('') } catch (err) { setError(messageOf(err)) } finally { setLoading(false) } }, [])
  useEffect(() => { void load() }, [load])
  const submit = async (event: FormEvent<HTMLFormElement>) => { event.preventDefault(); setSaving(true); setError(''); const raw = Object.fromEntries(new FormData(event.currentTarget).entries()); const payload = { ...raw, code: String(raw.code).toUpperCase() }; try { await api('/branches', { method: 'POST', body: JSON.stringify(payload) }); setOpen(false); await load() } catch (err) { setError(messageOf(err)) } finally { setSaving(false) } }
  const toggle = async (branch: Branch) => { setError(''); try { await api(`/branches/${branch.id}`, { method: 'PATCH', body: JSON.stringify({ is_active: !branch.is_active }) }); await load() } catch (err) { setError(messageOf(err)) } }
  return <><PageTitle title={tr("Agences")} subtitle={tr("Configurez les agences et les périmètres opérationnels de ProFix.")} action={<PrimaryButton onClick={() => setOpen(true)}><Plus size={17}/> {tr("Nouvelle agence")}</PrimaryButton>}/><Panel>{error && <InlineError text={error}/>}{loading ? <Loading/> : rows.length ? <div className="table-wrap"><table><thead><tr><th>{tr("AGENCE")}</th><th>CODE</th><th>VILLE</th><th>{tr("CONTACT")}</th><th>{tr("STATUT")}</th><th>{tr("ACTION")}</th></tr></thead><tbody>{rows.map(row => <tr key={row.id}><td><div className="primary-cell">{row.name}</div><div className="secondary-cell">{row.address || tr("Adresse non renseignée")}</div></td><td className="mono-cell">{row.code}</td><td>{row.city}</td><td>{row.phone || '—'}</td><td><StatusPill status={row.is_active ? 'active' : 'cancelled'}/></td><td><button className="action-link" onClick={() => void toggle(row)}>{row.is_active ? tr("Désactiver") : tr("Réactiver")}</button></td></tr>)}</tbody></table></div> : <Empty title={tr("Aucune agence")} text={tr("Créez la première agence pour répartir les équipes et les clients.")} action={<PrimaryButton onClick={() => setOpen(true)}><Plus size={16}/> {tr("Créer l'agence")}</PrimaryButton>}/>}</Panel>{open && <Modal title={tr("Créer une agence")} onClose={() => setOpen(false)}><form className="form-grid" onSubmit={submit}><div className="form-span"><Field label={tr("Nom de l'agence")}><TextInput name="name" required placeholder={tr("Agence Alger Centre")}/></Field></div><Field label={tr("Code unique")}><TextInput name="code" required minLength={2} maxLength={24} placeholder={tr("ALG-CENTRE")}/></Field><Field label={tr("Ville")}><TextInput name="city" required placeholder={tr("Alger")}/></Field><div className="form-span"><Field label={tr("Adresse")}><TextInput name="address" placeholder={tr("Adresse de l'agence")}/></Field></div><div className="form-span"><Field label={tr("Téléphone")}><TextInput name="phone" type="tel" placeholder="021 00 00 00"/></Field></div>{error && <div className="form-span"><InlineError text={error}/></div>}<div className="form-actions"><Button type="button" onClick={() => setOpen(false)}>{tr("Annuler")}</Button><PrimaryButton type="submit" disabled={saving}>{saving ? tr("Création...") : tr("Créer l'agence")}</PrimaryButton></div></form></Modal>}</>
}

function PartsPage({ user }: { user: User }) {
  const [rows, setRows] = useState<Part[]>([])
  const [branches, setBranches] = useState<Branch[]>([])
  const [q, setQ] = useState('')
  const [lowStock, setLowStock] = useState(false)
  const [statusFilter, setStatusFilter] = useState<'active' | 'inactive' | 'all'>('active')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [open, setOpen] = useState(false)
  const [adjustTarget, setAdjustTarget] = useState<Part | null>(null)
  const [editTarget, setEditTarget] = useState<Part | null>(null)
  const [historyTarget, setHistoryTarget] = useState<Part | null>(null)
  const [history, setHistory] = useState<StockMovement[]>([])
  const [saving, setSaving] = useState(false)
  const canManage = user.role !== 'technician'

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const query = new URLSearchParams({ page: '1', page_size: '100' })
      if (q.trim()) query.set('q', q.trim())
      if (statusFilter !== 'all') query.set('active', statusFilter === 'active' ? 'true' : 'false')
      if (lowStock) query.set('low_stock', 'true')
      const [inventory, branchData] = await Promise.all([
        api<Page<Part>>(`/parts?${query}`),
        user.role === 'admin' ? api<Branch[]>('/branches?active=true') : Promise.resolve([]),
      ])
      setRows(inventory.items)
      setBranches(branchData)
      setError('')
    } catch (err) { setError(messageOf(err)) } finally { setLoading(false) }
  }, [q, lowStock, statusFilter, user.role])
  useEffect(() => { void load() }, [load])

  const create = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault(); setSaving(true); setError('')
    const raw = Object.fromEntries(new FormData(event.currentTarget).entries())
    const payload = {
      ...raw,
      branch_id: user.role === 'admin' && raw.branch_id ? Number(raw.branch_id) : null,
      unit_price: Number(raw.unit_price), stock_quantity: Number(raw.stock_quantity), reorder_level: Number(raw.reorder_level),
    }
    try { await api('/parts', { method: 'POST', body: JSON.stringify(payload) }); setOpen(false); await load() }
    catch (err) { setError(messageOf(err)) } finally { setSaving(false) }
  }

  const adjust = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault(); if (!adjustTarget) return
    setSaving(true); setError('')
    const raw = Object.fromEntries(new FormData(event.currentTarget).entries())
    try {
      await api(`/parts/${adjustTarget.id}/adjust-stock`, { method: 'POST', body: JSON.stringify({ delta: Number(raw.delta), note: String(raw.note) }) })
      setAdjustTarget(null); await load()
    } catch (err) { setError(messageOf(err)) } finally { setSaving(false) }
  }

  const openHistory = async (part: Part) => {
    setHistoryTarget(part); setHistory([])
    try { setHistory(await api<StockMovement[]>(`/parts/${part.id}/movements`)) }
    catch (err) { setError(messageOf(err)) }
  }
  const updatePart = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault(); if (!editTarget) return
    setSaving(true); setError('')
    const raw = Object.fromEntries(new FormData(event.currentTarget).entries())
    const payload = {
      sku: String(raw.sku).trim(), name: String(raw.name).trim(),
      category: String(raw.category).trim(), unit: String(raw.unit).trim(),
      unit_price: Number(raw.unit_price), reorder_level: Number(raw.reorder_level),
      is_active: raw.is_active === 'on',
    }
    try { await api(`/parts/${editTarget.id}`, { method: 'PATCH', body: JSON.stringify(payload) }); setEditTarget(null); await load() }
    catch (err) { setError(messageOf(err)) } finally { setSaving(false) }
  }
  const branchMap = new Map(branches.map(branch => [branch.id, `${branch.name} · ${branch.city}`]))
  return <>
    <PageTitle title={tr("Pièces & stock")} subtitle={tr("Suivez les références, les niveaux de stock et les mouvements par agence.")} action={canManage ? <PrimaryButton onClick={() => setOpen(true)}><Plus size={17}/> {tr("Nouvelle référence")}</PrimaryButton> : undefined}/>
    <Panel>
      <div className="toolbar toolbar-wrap"><SearchBox value={q} onChange={setQ} placeholder={tr("Référence, désignation, catégorie...")}/><div className="toolbar-right"><SelectInput aria-label={tr("Filtrer par état")} value={statusFilter} onChange={event => setStatusFilter(event.target.value as 'active' | 'inactive' | 'all')}><option value="active">{tr("Références actives")}</option><option value="inactive">{tr("Références désactivées")}</option><option value="all">{tr("Toutes les références")}</option></SelectInput><SelectInput aria-label={tr("Filtrer le stock")} value={lowStock ? 'low' : 'all'} onChange={event => setLowStock(event.target.value === 'low')}><option value="all">{tr("Tout le stock")}</option><option value="low">{tr("Sous le seuil d'alerte")}</option></SelectInput><span className="table-count">{rows.length} {tr("référence(s)")}</span></div></div>
      {error && <InlineError text={error}/>}
      {loading ? <Loading/> : rows.length ? <div className="table-wrap"><table><thead><tr><th>{tr("RÉFÉRENCE")}</th><th>{tr("DÉSIGNATION")}</th><th>{tr("CATÉGORIE")}</th><th>{tr("AGENCE")}</th><th>STOCK</th><th>SEUIL</th><th>{tr("PRIX UNITAIRE")}</th><th>{tr("ACTIONS")}</th></tr></thead><tbody>{rows.map(part => <tr key={part.id}><td className="mono-cell">{part.sku}</td><td><div className="primary-cell">{part.name}</div><div className="secondary-cell">{tr("Unité : {0}", [part.unit])}</div></td><td>{part.category}</td><td>{part.branch_id ? branchMap.get(part.branch_id) || tr("Agence #{0}", [part.branch_id]) : tr("Stock central")}</td><td><strong className={Number(part.stock_quantity) <= Number(part.reorder_level) ? 'stock-low' : 'stock-ok'}>{Number(part.stock_quantity).toLocaleString(locale())} {part.unit}</strong></td><td>{Number(part.reorder_level).toLocaleString(locale())}</td><td>{money(part.unit_price)}</td><td><div className="row-actions">{canManage && <><button className="action-link" onClick={() => setEditTarget(part)}><Pencil size={12}/> {tr("Modifier")}</button><button className="action-link" onClick={() => setAdjustTarget(part)}>{tr("Ajuster")}</button></>}<button className="action-link" onClick={() => void openHistory(part)}>{tr("Historique")}</button></div></td></tr>)}</tbody></table></div> : <Empty title={tr("Aucune pièce enregistrée")} text={tr("Ajoutez les références utilisées par vos techniciens. Le stock initial sera journalisé automatiquement.")} action={canManage ? <PrimaryButton onClick={() => setOpen(true)}><Plus size={16}/> {tr("Ajouter une référence")}</PrimaryButton> : undefined}/>}
    </Panel>
    {open && <Modal title={tr("Nouvelle référence de pièce")} onClose={() => setOpen(false)}><form className="form-grid" onSubmit={create}><Field label={tr("Référence SKU")}><TextInput name="sku" required minLength={2} maxLength={64}/></Field><Field label={tr("Désignation")}><TextInput name="name" required minLength={2}/></Field><Field label={tr("Catégorie")}><TextInput name="category" required minLength={2} placeholder={tr("Régulation, froid, électrique...")}/></Field><Field label={tr("Unité")}><TextInput name="unit" defaultValue={tr("unité")} required/></Field><Field label={tr("Prix unitaire (DA)")}><TextInput name="unit_price" type="number" min="0" step="0.01" defaultValue="0" required/></Field><Field label={tr("Stock initial")}><TextInput name="stock_quantity" type="number" min="0" step="0.001" defaultValue="0" required/></Field><Field label={tr("Seuil de réapprovisionnement")}><TextInput name="reorder_level" type="number" min="0" step="0.001" defaultValue="0" required/></Field>{user.role === 'admin' && <Field label={tr("Agence")}><SelectInput name="branch_id" defaultValue=""><option value="">{tr("Stock central")}</option>{branches.map(branch => <option key={branch.id} value={branch.id}>{branch.name} — {branch.city}</option>)}</SelectInput></Field>}{error && <div className="form-span"><InlineError text={error}/></div>}<div className="form-actions"><Button type="button" onClick={() => setOpen(false)}>{tr("Annuler")}</Button><PrimaryButton type="submit" disabled={saving}>{saving ? tr("Création...") : tr("Créer la référence")}</PrimaryButton></div></form></Modal>}
    {editTarget && <Modal title={tr("Modifier la référence · {0}", [editTarget.sku])} onClose={() => setEditTarget(null)}><form className="form-grid" onSubmit={updatePart}><Field label={tr("Référence SKU")}><TextInput name="sku" required minLength={2} maxLength={64} defaultValue={editTarget.sku}/></Field><Field label={tr("Désignation")}><TextInput name="name" required minLength={2} defaultValue={editTarget.name}/></Field><Field label={tr("Catégorie")}><TextInput name="category" required minLength={2} defaultValue={editTarget.category}/></Field><Field label={tr("Unité")}><TextInput name="unit" required defaultValue={editTarget.unit}/></Field><Field label={tr("Prix unitaire (DA)")}><TextInput name="unit_price" type="number" min="0" step="0.01" required defaultValue={editTarget.unit_price}/></Field><Field label={tr("Seuil de réapprovisionnement")}><TextInput name="reorder_level" type="number" min="0" step="0.001" required defaultValue={editTarget.reorder_level}/></Field><label className="check-field"><input type="checkbox" name="is_active" defaultChecked={editTarget.is_active}/> {tr("Référence active")}</label>{error && <div className="form-span"><InlineError text={error}/></div>}<div className="form-actions"><Button type="button" onClick={() => setEditTarget(null)}>{tr("Annuler")}</Button><PrimaryButton type="submit" disabled={saving}>{saving ? tr("Enregistrement...") : tr("Enregistrer")}</PrimaryButton></div></form></Modal>}
    {adjustTarget && <Modal title={tr("Ajuster le stock · {0}", [adjustTarget.sku])} onClose={() => setAdjustTarget(null)}><p className="muted">{tr("Stock actuel : {0} {1}. Saisissez une valeur positive pour une entrée ou négative pour une sortie/rectification.", [Number(adjustTarget.stock_quantity).toLocaleString(locale()), adjustTarget.unit])}</p><form className="form-grid" onSubmit={adjust}><Field label={tr("Variation (+ / -)")}><TextInput name="delta" type="number" step="0.001" required placeholder={tr("Ex. 5 ou -2")}/></Field><Field label={tr("Motif obligatoire")}><TextInput name="note" required minLength={3} maxLength={500} placeholder={tr("Réception fournisseur, inventaire...")}/></Field>{error && <div className="form-span"><InlineError text={error}/></div>}<div className="form-actions"><Button type="button" onClick={() => setAdjustTarget(null)}>{tr("Annuler")}</Button><PrimaryButton type="submit" disabled={saving}>{saving ? tr("Enregistrement...") : tr("Valider le mouvement")}</PrimaryButton></div></form></Modal>}
    {historyTarget && <Modal title={tr("Historique · {0}", [historyTarget.sku])} onClose={() => setHistoryTarget(null)}>{history.length ? <div className="table-wrap"><table><thead><tr><th>DATE</th><th>TYPE</th><th>{tr("QUANTITÉ")}</th><th>MOTIF</th></tr></thead><tbody>{history.map(item => <tr key={item.id}><td>{dateTime(item.created_at)}</td><td>{item.movement_type}</td><td>{item.quantity} {historyTarget.unit}</td><td>{item.note}</td></tr>)}</tbody></table></div> : <Empty title={tr("Aucun mouvement")} text={tr("Les entrées et sorties de stock apparaîtront ici.")}/>}</Modal>}
  </>
}

function InterventionOperationsModal({ row, onClose, onChanged }: { row: Intervention; onClose: () => void; onChanged: () => Promise<void> }) {
  const [attachments, setAttachments] = useState<Attachment[]>([])
  const [usedParts, setUsedParts] = useState<PartUsage[]>([])
  const [availableParts, setAvailableParts] = useState<Part[]>([])
  const [selectedPart, setSelectedPart] = useState('')
  const [quantity, setQuantity] = useState('1')
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const canMutate = row.status !== 'completed' && row.status !== 'cancelled'
  const load = useCallback(async () => {
    setLoading(true)
    try {
      const [files, usage, stock] = await Promise.all([
        api<Attachment[]>(`/interventions/${row.id}/attachments`),
        api<PartUsage[]>(`/interventions/${row.id}/parts`),
        fetchAll<Part>('/parts'),
      ])
      setAttachments(files); setUsedParts(usage); setAvailableParts(stock); setError('')
    } catch (err) { setError(messageOf(err)) } finally { setLoading(false) }
  }, [row.id])
  useEffect(() => { void load() }, [load])
  const upload = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault(); setSaving(true); setError('')
    const formElement = event.currentTarget
    const form = new FormData(formElement); const file = form.get('file')
    if (!(file instanceof File) || !file.size) { setError(tr('Sélectionnez un fichier.')); setSaving(false); return }
    const body = new FormData(); body.append('file', file)
    try { await api(`/interventions/${row.id}/attachments`, { method: 'POST', body }); await load(); formElement.reset() }
    catch (err) { setError(messageOf(err)) } finally { setSaving(false) }
  }
  const consume = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault(); setSaving(true); setError('')
    try { await api(`/interventions/${row.id}/parts`, { method: 'POST', body: JSON.stringify({ part_id: Number(selectedPart), quantity: Number(quantity) }) }); setSelectedPart(''); setQuantity('1'); await load(); await onChanged() }
    catch (err) { setError(messageOf(err)) } finally { setSaving(false) }
  }
  return <Modal title={tr("Documents & pièces · {0}", [row.reference])} onClose={onClose}>
    {error && <InlineError text={error}/>}
    {loading ? <Loading/> : <div className="operations-stack">
      <section><div className="panel-heading"><div><h2>{tr("Documents de l'intervention")}</h2><p>{tr("Photos de preuve, documents PDF et pièces jointes (8 Mo maximum par fichier).")}</p></div><Paperclip size={18}/></div>
        {attachments.length ? <div className="document-list">{attachments.map(file => <a key={file.id} href={`/api/v1/attachments/${file.id}/download`} target="_blank" rel="noreferrer"><FileText size={16}/><span>{file.original_filename}<small>{Math.ceil(file.size_bytes / 1024)} {tr("Ko")}</small></span><Download size={15}/></a>)}</div> : <p className="muted">{tr("Aucun document ajouté.")}</p>}
        {canMutate && <form className="inline-upload" onSubmit={upload}><input aria-label={tr("Fichier à joindre")} type="file" name="file" accept="image/jpeg,image/png,image/webp,application/pdf" required/><PrimaryButton type="submit" disabled={saving}>{saving ? tr("Envoi...") : tr("Joindre le fichier")}</PrimaryButton></form>}
      </section>
      <section><div className="panel-heading"><div><h2>{tr("Pièces consommées")}</h2><p>{tr("Chaque consommation met à jour le stock de l'agence et est journalisée.")}</p></div><Boxes size={18}/></div>
        {usedParts.length ? <div className="table-wrap"><table><thead><tr><th>{tr("PIÈCE")}</th><th>{tr("QUANTITÉ")}</th><th>{tr("PRIX UNITAIRE")}</th><th>TOTAL</th></tr></thead><tbody>{usedParts.map(part => <tr key={part.id}><td>{part.sku} · {part.name}</td><td>{part.quantity} {part.unit}</td><td>{money(part.unit_price)}</td><td>{money(part.line_total)}</td></tr>)}</tbody></table></div> : <p className="muted">{tr("Aucune pièce enregistrée pour cette intervention.")}</p>}
        {canMutate && <form className="inline-upload" onSubmit={consume}><select className="input" aria-label={tr("Pièce à utiliser")} value={selectedPart} onChange={event => setSelectedPart(event.target.value)} required><option value="">{tr("Sélectionner une pièce disponible")}</option>{availableParts.filter(part => Number(part.stock_quantity) > 0).map(part => <option key={part.id} value={part.id}>{tr("{0} · {1} · stock {2}", [part.sku, part.name, part.stock_quantity])}</option>)}</select><input className="input quantity-input" aria-label={tr("Quantité")} type="number" min="0.001" step="0.001" value={quantity} onChange={event => setQuantity(event.target.value)} required/><PrimaryButton type="submit" disabled={saving || !selectedPart}>{tr("Consommer")}</PrimaryButton></form>}
      </section>
    </div>}
    <div className="form-actions"><Button type="button" onClick={onClose}>{tr("Fermer")}</Button></div>
  </Modal>
}

function PasswordChangeModal({ onClose, onSuccess }: { onClose: () => void; onSuccess: () => void }) {
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault(); setError(''); setSaving(true)
    const form = new FormData(event.currentTarget)
    const current_password = String(form.get('current_password') || '')
    const new_password = String(form.get('new_password') || '')
    const confirm = String(form.get('confirm_password') || '')
    if (new_password !== confirm) { setError(tr('La confirmation ne correspond pas au nouveau mot de passe.')); setSaving(false); return }
    try { await api('/auth/change-password', { method: 'POST', body: JSON.stringify({ current_password, new_password }) }); onSuccess() }
    catch (err) { setError(messageOf(err)) } finally { setSaving(false) }
  }
  return <Modal title={tr("Sécurité du compte")} onClose={onClose}><form className="form-grid" onSubmit={submit}><div className="form-span"><Field label={tr("Mot de passe actuel")}><TextInput type="password" name="current_password" autoComplete="current-password" required/></Field></div><div className="form-span"><Field label={tr("Nouveau mot de passe")} hint={tr("12 caractères minimum. Les autres sessions seront révoquées.")}><TextInput type="password" name="new_password" autoComplete="new-password" minLength={12} required/></Field></div><div className="form-span"><Field label={tr("Confirmer le nouveau mot de passe")}><TextInput type="password" name="confirm_password" autoComplete="new-password" minLength={12} required/></Field></div>{error && <div className="form-span"><InlineError text={error}/></div>}<div className="form-actions"><Button type="button" onClick={onClose}>{tr("Annuler")}</Button><PrimaryButton type="submit" disabled={saving}><KeyRound size={15}/>{saving ? tr("Modification...") : tr("Modifier le mot de passe")}</PrimaryButton></div></form></Modal>}

function InlineError({ text }: { text: string }) { return <div className="inline-error"><AlertCircle size={15}/>{text}</div> }
function toDateTimeLocal(value: string | null | undefined) { if (!value) return ''; const date = new Date(value); return new Date(date.getTime() - date.getTimezoneOffset() * 60000).toISOString().slice(0, 16) }
function initials(name: string) { return name.split(/\s+/).slice(0, 2).map(part => part[0]?.toUpperCase()).join('') }
function roleLabel(role: Role) { return ({ admin: tr('Administrateur'), manager: tr('Gestionnaire'), technician: tr('Technicien') })[role] }
function viewLabel(view: View) { return ({ dashboard: tr('Vue d’ensemble'), customers: tr('Clients'), equipment: tr('Équipements'), interventions: tr('Interventions'), contracts: tr('Contrats'), team: tr('Équipe'), branches: tr('Agences'), parts: tr('Pièces & stock'), billing: tr('Facturation'), planning: tr('Planning'), monitoring: tr('Surveillance'), security: tr('Sécurité'), audit: tr('Journal d’audit') })[view] }
function messageOf(error: unknown) { return error instanceof Error ? error.message : tr('Une erreur est survenue. Réessayez.') }

export default App
