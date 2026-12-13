import { useState, type FormEvent } from 'react'
import { AlertCircle, CheckCircle2, ShieldCheck, Snowflake } from 'lucide-react'
import { api, ApiError } from '../lib/api'
import { Field, PrimaryButton, TextInput } from '../components/ui'
import { tr } from '../lib/i18n'
import { LangToggle } from '../components/LangToggle'

export type LoginHandler = (email: string, password: string, totp?: string) => Promise<void>

function Shell({ children, onHome }: { children: React.ReactNode; onHome?: () => void }) {
  return <div className="login-screen">
    <div className="login-art" aria-hidden="true"><div className="login-orbit orbit-one" /><div className="login-orbit orbit-two" /><div className="login-art-content"><div className="brand-symbol brand-symbol-large"><Snowflake size={34} /></div><div className="login-wordmark">{tr("PROFIX")}<span>FROID</span></div><p>{tr("La maintenance professionnelle,")}<br />{tr("enfin maîtrisée.")}</p><div className="login-art-foot"><span /><span>{tr("GESTION · INTERVENTION · PERFORMANCE")}</span></div></div></div>
    <main className="login-side"><LangToggle className="lang-floating" /><div className="login-form">{onHome && <button type="button" className="back-home" onClick={onHome}>{tr("← Retour à l’accueil")}</button>}{children}</div><div className="login-bottom">© {new Date().getFullYear()} {tr("ProFix Froid. Tous droits réservés.")}</div></main>
  </div>
}

export function LoginScreen({ onLogin, onForgot, onHome }: { onLogin: LoginHandler; onForgot: () => void; onHome?: () => void }) {
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [totp, setTotp] = useState('')
  const [needCode, setNeedCode] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const submit = async (event: FormEvent) => {
    event.preventDefault(); setBusy(true); setError('')
    try { await onLogin(email, password, needCode ? totp : undefined) }
    catch (err) {
      if (err instanceof ApiError && err.message === 'MFA_REQUIRED') { setNeedCode(true); setError('') }
      else setError(err instanceof Error ? err.message : tr('Connexion impossible'))
    } finally { setBusy(false) }
  }
  return <Shell onHome={onHome}>
    <form onSubmit={submit}>
      <div className="eyebrow">{tr("ESPACE PROFESSIONNEL")}</div><h1>{tr("Bon retour.")}</h1><p className="muted">{tr("Connectez-vous à votre espace de gestion ProFix Froid.")}</p>
      {error && <div className="alert alert-error" role="alert"><AlertCircle size={17} />{error}</div>}
      <Field label={tr("Adresse e-mail")}><TextInput type="email" autoComplete="username" value={email} onChange={e => setEmail(e.target.value)} placeholder={tr("nom@entreprise.dz")} required disabled={needCode} /></Field>
      <Field label={tr("Mot de passe")}><TextInput type="password" autoComplete="current-password" value={password} onChange={e => setPassword(e.target.value)} placeholder={tr("Votre mot de passe")} required disabled={needCode} /></Field>
      {needCode && <Field label={tr("Code de l’application d’authentification")} hint={tr("6 chiffres, renouvelés toutes les 30 secondes.")}><TextInput inputMode="numeric" autoComplete="one-time-code" maxLength={7} value={totp} onChange={e => setTotp(e.target.value)} placeholder="123 456" required autoFocus /></Field>}
      <PrimaryButton type="submit" disabled={busy}>{busy ? tr("Connexion...") : needCode ? tr("Valider le code") : tr("Se connecter")}<span>→</span></PrimaryButton>
      {!needCode && <div style={{ marginTop: 14, textAlign: 'center' }}><button type="button" className="link-button" onClick={onForgot}>{tr("Mot de passe oublié ?")}</button></div>}
      <div className="login-security"><ShieldCheck size={15} /> {tr("Connexion sécurisée · Accès réservé")}</div>
    </form>
  </Shell>
}

export function ForgotPasswordScreen({ onBack }: { onBack: () => void }) {
  const [email, setEmail] = useState('')
  const [sent, setSent] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const submit = async (event: FormEvent) => {
    event.preventDefault(); setBusy(true); setError('')
    try { await api('/auth/forgot-password', { method: 'POST', body: JSON.stringify({ email }) }); setSent(true) }
    catch (err) { setError(err instanceof Error ? err.message : tr('Envoi impossible')) } finally { setBusy(false) }
  }
  return <Shell>
    <form onSubmit={submit}>
      <div className="eyebrow">{tr("RÉINITIALISATION")}</div><h1>{tr("Mot de passe oublié")}</h1><p className="muted">{tr("Saisissez votre e-mail : si un compte existe, un lien valable 30 minutes vous sera envoyé.")}</p>
      {error && <div className="alert alert-error" role="alert"><AlertCircle size={17} />{error}</div>}
      {sent ? <div className="alert alert-ok" role="status"><CheckCircle2 size={17} />{tr("Si ce compte existe, un e-mail vient d’être envoyé.")}</div> : <>
        <Field label={tr("Adresse e-mail")}><TextInput type="email" value={email} onChange={e => setEmail(e.target.value)} required autoComplete="username" /></Field>
        <PrimaryButton type="submit" disabled={busy}>{busy ? tr("Envoi...") : tr("Envoyer le lien")}<span>→</span></PrimaryButton></>}
      <div style={{ marginTop: 14, textAlign: 'center' }}><button type="button" className="link-button" onClick={onBack}>{tr("Retour à la connexion")}</button></div>
    </form>
  </Shell>
}

export function ResetPasswordScreen({ token, onDone }: { token: string; onDone: () => void }) {
  const [password, setPassword] = useState('')
  const [confirm, setConfirm] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [done, setDone] = useState(false)
  const submit = async (event: FormEvent) => {
    event.preventDefault(); setError('')
    if (password !== confirm) { setError(tr('Les deux mots de passe ne correspondent pas.')); return }
    setBusy(true)
    try { await api('/auth/reset-password', { method: 'POST', body: JSON.stringify({ token, new_password: password }) }); setDone(true) }
    catch (err) { setError(err instanceof Error ? err.message : tr('Réinitialisation impossible')) } finally { setBusy(false) }
  }
  return <Shell>
    <form onSubmit={submit}>
      <div className="eyebrow">{tr("NOUVEAU MOT DE PASSE")}</div><h1>{tr("Réinitialisation")}</h1><p className="muted">{tr("Choisissez un mot de passe d’au moins 12 caractères.")}</p>
      {error && <div className="alert alert-error" role="alert"><AlertCircle size={17} />{error}</div>}
      {done ? <><div className="alert alert-ok" role="status"><CheckCircle2 size={17} />{tr("Mot de passe modifié. Toutes vos sessions ont été fermées.")}</div><PrimaryButton type="button" onClick={onDone}>{tr("Se connecter")}<span>→</span></PrimaryButton></> : <>
        <Field label={tr("Nouveau mot de passe")}><TextInput type="password" autoComplete="new-password" minLength={12} value={password} onChange={e => setPassword(e.target.value)} required /></Field>
        <Field label={tr("Confirmation")}><TextInput type="password" autoComplete="new-password" minLength={12} value={confirm} onChange={e => setConfirm(e.target.value)} required /></Field>
        <PrimaryButton type="submit" disabled={busy}>{busy ? tr("Enregistrement...") : tr("Enregistrer")}<span>→</span></PrimaryButton></>}
    </form>
  </Shell>
}
