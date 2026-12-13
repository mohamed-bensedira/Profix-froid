# Guide utilisateur — ProFix Froid v1.0

**Premier démarrage** : créez l'administrateur (`python -m scripts.create_admin --email ... --name ...`), puis renseignez `COMPANY_*` dans `.env` (nom, adresse, NIF… obligatoires pour émettre des factures en production).

**Cycle de facturation** : Devis (brouillon → envoyé → accepté) → *Facturer* → facture brouillon modifiable → *Émettre* (numéro définitif, identité client figée) → règlements → *Payée*. Une facture émise n'est plus modifiable : on l'annule avec un motif (impossible si des règlements existent). Une intervention terminée se facture via le bouton *Facturer*.

**Sécurité** : menu *Sécurité* → activer la double authentification (Google Authenticator/FreeOTP). Authenticator perdu : un administrateur la réinitialise depuis l'équipe. Compte verrouillé après 5 échecs (15 min) : déblocage par un admin/gestionnaire.

**Mot de passe oublié** : lien valable 30 min, usage unique, ferme toutes les sessions. Nécessite SMTP.

**Planning** : vue hebdomadaire des interventions planifiées/en cours. Les visites préventives sont générées automatiquement (`SCHEDULER_ENABLED=true`) ou à la demande depuis un contrat.

**Factures d'abonnement** : le bouton *Factures d'abonnement* (page Facturation) crée un brouillon par contrat actif et par mois, au montant `monthly_fee` du contrat. Si le contrat commence ou se termine dans le mois, seul le nombre de jours couverts est facturé (prorata). Un même contrat et un même mois ne sont jamais facturés deux fois. Le planificateur fait la même chose pour le mois courant (`SCHEDULER_ENABLED=true`). Un brouillon supprimé peut être régénéré ; une facture émise puis annulée aussi.

**Journal d'audit** (admin) : connexions, échecs, modifications sensibles, facturation.
