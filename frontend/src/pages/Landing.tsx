import {
  ArrowRight, Boxes, Building2, CalendarDays, Check, ClipboardList, FileText, KeyRound, Receipt, ScrollText,
  ShieldCheck, Smartphone, Snowflake, Users, Wrench,
} from 'lucide-react'
import './landing.css'
import { tr } from '../lib/i18n'
import { LangToggle } from '../components/LangToggle'
import { ThemeToggle } from '../components/ThemeToggle'

const modules = () => [
  { icon: Users, title: tr("Clients & équipements"), text: tr("Une fiche par client, un dossier par frigo : marque, série, emplacement, dernière et prochaine maintenance.") },
  { icon: Wrench, title: tr("Interventions"), text: tr("Demande, affectation, démarrage, clôture avec diagnostic et travaux. Chaque changement d’état est horodaté.") },
  { icon: FileText, title: tr("Contrats & visites"), text: tr("Fréquence de visite par contrat. Les interventions préventives sont générées à l’avance, sans doublon.") },
  { icon: CalendarDays, title: tr("Planning"), text: tr("La semaine en un coup d’œil, avec les urgences et les interventions en retard.") },
  { icon: Boxes, title: tr("Pièces & stock"), text: tr("Stock par agence, mouvements tracés, pièces consommées directement sur l’intervention.") },
  { icon: Receipt, title: tr("Devis & factures"), text: tr("Devis, factures, règlements et exports. TVA configurable, mentions légales (NIF, RC, NIS, AI) à renseigner.") },
  { icon: ClipboardList, title: tr("Rapports PDF"), text: tr("Un rapport d’intervention PDF à remettre au client. Photos et documents rattachés à chaque intervention.") },
  { icon: Building2, title: tr("Multi-agences"), text: tr("Chaque agence voit ses clients, ses équipes et son stock. L’administrateur garde la vue d’ensemble.") },
]

const steps = () => [
  { n: '01', title: tr("Signaler"), text: tr("Le gérant crée l’intervention : client, équipement, priorité, symptômes.") },
  { n: '02', title: tr("Affecter"), text: tr("Un technicien et une date. Rien ne démarre sans les deux.") },
  { n: '03', title: tr("Intervenir"), text: tr("Sur le téléphone : démarrer, ajouter pièces et photos, noter le diagnostic.") },
  { n: '04', title: tr("Clôturer"), text: tr("Compte rendu obligatoire, rapport PDF, puis brouillon de facture en un clic.") },
]

const trust = () => [
  'Connexion par cookie sécurisé, mots de passe Argon2',
  'Double authentification (MFA) et verrouillage après échecs',
  'Rôles administrateur, gestionnaire, technicien',
  'Cloisonnement des données par agence',
  'Journal d’audit des actions sensibles',
  'Scripts de sauvegarde et de restauration',
]

export function Landing({ onLogin }: { onLogin: () => void }) {
  return <div className="lp">
    <header className="lp-nav">
      <a className="lp-brand" href="#top"><span className="lp-mark"><Snowflake size={22} aria-hidden /></span>{tr("PROFIX")}<b>FROID</b></a>
      <nav aria-label={tr("Sections")}><a href="#parcours">{tr("Parcours")}</a><a href="#modules">{tr("Modules")}</a><a href="#terrain">{tr("Terrain")}</a><a href="#confiance">{tr("Confiance")}</a></nav>
      <div className="lp-nav-actions"><ThemeToggle className="lang-on-dark" /><LangToggle className="lang-on-dark" /><button className="lp-btn lp-btn-ice" onClick={onLogin}>{tr("Se connecter")}</button></div>
    </header>

    <main id="top">
      <section className="lp-hero">
        <div className="lp-hero-copy">
          <p className="lp-kicker">{tr("Maintenance frigorifique · commerces professionnels")}</p>
          <h1>{tr("Chaque frigo a son dossier.")}<br /><span>{tr("Chaque panne, son suivi.")}</span></h1>
          <p className="lp-lead">{tr("ProFix Froid aide les entreprises de maintenance à gérer clients, équipements, contrats, interventions, pièces et facturation, du bureau jusqu’au camion du technicien.")}</p>
          <div className="lp-cta">
            <button className="lp-btn lp-btn-ice lp-btn-xl" onClick={onLogin}>{tr("Accéder à mon espace")} <ArrowRight size={20} aria-hidden /></button>
            <a className="lp-btn lp-btn-line lp-btn-xl" href="#parcours">{tr("Voir le parcours")}</a>
          </div>
          <p className="lp-note">{tr("Version 1.0 release candidate — en phase de validation avant les premiers pilotes.")}</p>
        </div>

        <figure className="lp-gauge" aria-label={tr("Exemple : parcours d’une intervention, de la demande à la clôture")}>
          <figcaption>{tr("Exemple d’intervention")}</figcaption>
          <div className="lp-gauge-card">
            <div className="lp-gauge-head"><code>{tr("INT-000142")}</code><span className="lp-tag lp-tag-hot">{tr("Urgente")}</span></div>
            <strong>{tr("Chambre froide : la température ne descend plus")}</strong>
            <ol className="lp-scale">
              <li className="done"><i /><span>{tr("Demandée")}</span><em>{tr("Boucherie centrale")}</em></li>
              <li className="done"><i /><span>{tr("Planifiée")}</span><em>{tr("Technicien affecté")}</em></li>
              <li className="now"><i /><span>{tr("En cours")}</span><em>{tr("Diagnostic sur place")}</em></li>
              <li><i /><span>{tr("Terminée")}</span><em>{tr("Rapport PDF")}</em></li>
            </ol>
          </div>
        </figure>
      </section>

      <section className="lp-strip" aria-label={tr("Ce que couvre ProFix")}>
        <ul>{['Clients', 'Équipements', 'Contrats', 'Interventions', 'Planning', 'Stock', 'Devis', 'Factures'].map(x => <li key={x}>{tr(x)}</li>)}</ul>
      </section>

      <section id="parcours" className="lp-section">
        <p className="lp-eyebrow">{tr("Du signalement au froid retrouvé")}</p>
        <h2>{tr("Un parcours simple, sans papier perdu")}</h2>
        <ol className="lp-steps">{steps().map(s => <li key={s.n}><span>{s.n}</span><h3>{s.title}</h3><p>{s.text}</p></li>)}</ol>
      </section>

      <section id="modules" className="lp-section lp-section-tint">
        <p className="lp-eyebrow">{tr("Tout au même endroit")}</p>
        <h2>{tr("Les modules de la plateforme")}</h2>
        <ul className="lp-grid">{modules().map(m => <li key={m.title}><m.icon size={26} aria-hidden /><h3>{m.title}</h3><p>{m.text}</p></li>)}</ul>
      </section>

      <section id="terrain" className="lp-section lp-field">
        <div>
          <p className="lp-eyebrow">{tr("Pensé pour le technicien")}</p>
          <h2>{tr("Un écran qu’on utilise d’une main, gants aux doigts")}</h2>
          <ul className="lp-checks">
            <li><Check size={20} aria-hidden />{tr("Textes lisibles, boutons de 56 px")}</li>
            <li><Check size={20} aria-hidden />{tr("Une action claire par carte : Démarrer, puis Terminer")}</li>
            <li><Check size={20} aria-hidden />{tr("Pièces et photos ajoutées depuis l’intervention")}</li>
            <li><Check size={20} aria-hidden />{tr("Barre de navigation en bas, à portée de pouce")}</li>
          </ul>
        </div>
        <div className="lp-phone" role="img" aria-label={tr("Aperçu de l’écran mobile du technicien : deux cartes d’intervention avec un gros bouton d’action")}>
          <div className="lp-phone-top">{tr("Mes interventions")}</div>
          <div className="lp-card hot"><b>{tr("Chambre froide · ne descend plus")}</b><span>{tr("Aujourd’hui 14:00")}</span><div className="lp-fake-btn">{tr("Démarrer →")}</div></div>
          <div className="lp-card"><b>{tr("Vitrine réfrigérée · entretien")}</b><span>{tr("Demain 09:30")}</span><div className="lp-fake-btn alt">{tr("Voir le détail")}</div></div>
          <div className="lp-phone-bar"><span className="on"><Wrench size={18} aria-hidden />{tr("Interv.")}</span><span><CalendarDays size={18} aria-hidden />{tr("Planning")}</span><span><Boxes size={18} aria-hidden />{tr("Stock")}</span><span><Smartphone size={18} aria-hidden />{tr("Compte")}</span></div>
        </div>
      </section>

      <section className="lp-section">
        <p className="lp-eyebrow">{tr("Trois profils, trois vues")}</p>
        <h2>{tr("Chacun voit ce dont il a besoin")}</h2>
        <ul className="lp-roles">
          <li><ShieldCheck size={26} aria-hidden /><h3>{tr("Administrateur")}</h3><p>{tr("Agences, équipe, journal d’audit, paramètres et sécurité.")}</p></li>
          <li><Users size={26} aria-hidden /><h3>{tr("Gestionnaire d’agence")}</h3><p>{tr("Clients, contrats, planning, stock, devis et factures de son agence.")}</p></li>
          <li><Wrench size={26} aria-hidden /><h3>{tr("Technicien")}</h3><p>{tr("Ses interventions du jour, pièces, pièces jointes et compte rendu.")}</p></li>
        </ul>
      </section>

      <section id="confiance" className="lp-section lp-trust">
        <div>
          <p className="lp-eyebrow lp-eyebrow-ice">{tr("Sécurité et rigueur")}</p>
          <h2>{tr("Des données de clients, traitées sérieusement")}</h2>
          <p>{tr("Voici ce que le code actuel met en place. Un audit de sécurité externe reste à réaliser avant une mise en production à grande échelle.")}</p>
        </div>
        <ul>{trust().map(t => <li key={t}><KeyRound size={20} aria-hidden />{tr(t)}</li>)}</ul>
      </section>

      <section className="lp-final">
        <ScrollText size={30} aria-hidden />
        <h2>{tr("Prêt à ouvrir le dossier du premier frigo ?")}</h2>
        <button className="lp-btn lp-btn-ice lp-btn-xl" onClick={onLogin}>{tr("Se connecter")} <ArrowRight size={20} aria-hidden /></button>
      </section>
    </main>

    <footer className="lp-foot"><span>© {new Date().getFullYear()} {tr("ProFix Froid")}</span><span>{tr("Plateforme de gestion de maintenance frigorifique")}</span></footer>
  </div>
}
