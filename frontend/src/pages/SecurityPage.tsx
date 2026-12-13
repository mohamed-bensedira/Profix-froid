import { useEffect, useState, type FormEvent } from 'react'
import { AlertCircle, CheckCircle2, ShieldCheck } from 'lucide-react'
import { api } from '../lib/api'
import type { MfaSetup, User } from '../lib/types'
import { Button, Field, PageTitle, Panel, PrimaryButton, TextInput } from '../components/ui'
import { tr } from '../lib/i18n'

const messageOf = (error: unknown) => (error instanceof Error ? error.message : tr('Une erreur est survenue.'))

export function SecurityPage({ user, onUserChange }: { user: User; onUserChange: (user: User) => void }) {
  const [setup, setSetup] = useState<MfaSetup | null>(null)
  const [code, setCode] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [info, setInfo] = useState('')
  const [busy, setBusy] = useState(false)
  useEffect(() => { setError(''); setInfo('') }, [user.mfa_enabled])

  const start = async () => { setBusy(true); setError(''); try { setSetup(await api<MfaSetup>('/auth/mfa/setup', { method: 'POST' })) } catch (err) { setError(messageOf(err)) } finally { setBusy(false) } }
  const enable = async (event: FormEvent) => {
    event.preventDefault(); setBusy(true); setError('')
    try { onUserChange(await api<User>('/auth/mfa/enable', { method: 'POST', body: JSON.stringify({ code }) })); setSetup(null); setCode(''); setInfo(tr('Double authentification activée.')) }
    catch (err) { setError(messageOf(err)) } finally { setBusy(false) }
  }
  const disable = async (event: FormEvent) => {
    event.preventDefault(); setBusy(true); setError('')
    try { onUserChange(await api<User>('/auth/mfa/disable', { method: 'POST', body: JSON.stringify({ password, code }) })); setCode(''); setPassword(''); setInfo(tr('Double authentification désactivée.')) }
    catch (err) { setError(messageOf(err)) } finally { setBusy(false) }
  }

  return <>
    <PageTitle title={tr("Sécurité du compte")} subtitle={tr("Protégez votre accès avec une application d’authentification (Google Authenticator, FreeOTP…).")} />
    <Panel className="panel-pad">
      <div className="stack" style={{ maxWidth: 520 }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}><ShieldCheck size={20} /><strong>{tr("Double authentification (TOTP) :")} {user.mfa_enabled ? tr("activée") : tr("désactivée")}</strong></div>
        {info && <div className="alert alert-ok" role="status"><CheckCircle2 size={16} />{info}</div>}
        {error && <div className="alert alert-error" role="alert"><AlertCircle size={16} />{error}</div>}
        {!user.mfa_enabled && !setup && <><p className="muted" style={{ margin: 0 }}>{tr("Recommandé pour les administrateurs et gestionnaires : même si votre mot de passe est volé, le compte reste protégé.")}</p><div><PrimaryButton onClick={start} disabled={busy}>{tr("Configurer la double authentification")}</PrimaryButton></div></>}
        {!user.mfa_enabled && setup && <form className="stack" onSubmit={enable}>
          <p style={{ margin: 0, fontSize: 15 }}>{tr("1. Scannez ce QR code avec votre application, ou saisissez la clé manuellement.")}</p>
          <div className="qr-box" aria-label={tr("QR code d’enrôlement")} dangerouslySetInnerHTML={{ __html: setup.qr_svg }} />
          <div className="secret-code" aria-label={tr("Clé secrète")}>{setup.secret}</div>
          <Field label={tr("2. Saisissez le code à 6 chiffres affiché")}><TextInput inputMode="numeric" autoComplete="one-time-code" pattern="[0-9 ]{6,7}" maxLength={7} value={code} onChange={e => setCode(e.target.value)} required /></Field>
          <div className="row-actions"><Button type="button" onClick={() => setSetup(null)}>{tr("Annuler")}</Button><PrimaryButton type="submit" disabled={busy}>{tr("Activer")}</PrimaryButton></div>
        </form>}
        {user.mfa_enabled && <form className="stack" onSubmit={disable}>
          <p className="muted" style={{ margin: 0 }}>{tr("Pour désactiver, confirmez votre mot de passe et un code valide.")}</p>
          <Field label={tr("Mot de passe")}><TextInput type="password" autoComplete="current-password" value={password} onChange={e => setPassword(e.target.value)} required /></Field>
          <Field label={tr("Code à 6 chiffres")}><TextInput inputMode="numeric" autoComplete="one-time-code" maxLength={7} value={code} onChange={e => setCode(e.target.value)} required /></Field>
          <div><Button type="submit" disabled={busy}>{tr("Désactiver la double authentification")}</Button></div>
        </form>}
      </div>
    </Panel>
  </>
}
