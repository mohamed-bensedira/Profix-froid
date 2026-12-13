# Changelog

## Non publié — Exploitation : pool PostgreSQL, test de charge, guide

- Pool de connexions PostgreSQL réglable par l’environnement : `DB_POOL_SIZE`, `DB_MAX_OVERFLOW`, `DB_POOL_TIMEOUT`, `DB_POOL_RECYCLE`. Ignoré avec SQLite.
- Nouveau script `scripts/loadtest.py` (sans dépendance) : connexion, requêtes en parallèle, débit, p50/p95/p99 et taux d’erreur.
- Guide d’exploitation complété : réglages PostgreSQL, sauvegarde planifiée, supervision, incident, rotation des secrets, conservation des données.
- Mesure de référence : 104 req/s à 10 clients simultanés, p95 166 ms, 0 erreur (PostgreSQL 16.2, 1 processus Uvicorn).

## Non publié — Thème sombre, tableau de bord personnalisable, animations

- Thème sombre complet, choisi avec le bouton ☾/☀ dans la barre du haut et sur l’accueil publique. Le choix est gardé dans le navigateur (`localStorage`), appliqué avant le premier rendu pour éviter un flash clair.
- Tableau de bord personnalisable : bouton « Personnaliser », cases à cocher pour les indicateurs, la facturation, le planning, la surveillance et les interventions récentes. Le choix survit au rechargement.
- Animations : compteurs qui montent de 0, entrée en fondu des cartes et des panneaux, dérive de givre sur l’accueil et pulsation discrète de la carte d’exemple. Toutes sont coupées si le système demande moins de mouvement.
- Tous les tableaux passent en cartes empilées sous 760 px (clients, équipements, contrats, équipe, journal d’audit), avec le libellé de chaque champ. La colonne TOTAL n’est plus coupée, ni dans la liste ni dans le détail d’une facture.
- Navigation de l’accueil : les liens de section se cachent sous 900 px et les boutons passent sur une deuxième ligne, sans débordement horizontal.

## Non publié — Facturation des abonnements

- Génération automatique des factures d'abonnement mensuel depuis les contrats actifs : un brouillon par contrat et par mois (`period_start`/`period_end` sur la facture, `contract_id` pour la traçabilité).
- Idempotence garantie par l'index partiel `uq_invoice_contract_period` et une vérification avant création ; un brouillon supprimé peut être régénéré, une facture annulée aussi.
- Nouveaux points d'entrée : `GET /api/v1/subscriptions/preview?period=AAAA-MM` (contrats concernés, montants, déjà facturés) et `POST /api/v1/subscriptions/generate` (création des brouillons, filtrée par agence pour un gestionnaire).
- Prorata : le mois où le contrat commence ou se termine est facturé au nombre de jours couverts (montant = `monthly_fee` × jours / jours du mois, arrondi au centime). Un contrat qui couvre tout le mois garde le tarif plein.
- Le planificateur crée aussi les brouillons du mois courant à chaque passage ; aucun doublon possible.
- Interface Facturation : bouton « Factures d'abonnement » et période affichée sur la facture.
- Migration `0007_subscription_invoices`.

## 1.0.0-rc1

**Facturation (Algérie)** — devis `DV-AAAA-NNNN` et factures `FA-AAAA-NNNN` numérotés sans trou (numéro attribué à l'émission, jamais réutilisé après annulation), TVA 0/9/19 %, identité fiscale client (NIF, RC, NIS, AI) figée sur la facture, montant en lettres, RIB, règlements partiels/totaux avec protection contre le sur-paiement, annulation motivée, facture générée depuis une intervention terminée, PDF, exports CSV (séparateur `;`, BOM, protection contre l'injection de formules), indicateurs (facturé du mois, encours, retards).
**Sécurité** — verrouillage de compte persistant (429 + Retry-After) avec déblocage admin, double authentification TOTP (anti-rejeu, réinitialisation admin), mot de passe oublié par jetons hachés à usage unique (sessions révoquées), journal d'audit consultable (admin), en-têtes de sécurité aussi sur les rejets CSRF, égalisation du temps de réponse pour comptes inconnus.
**Exploitation** — planificateur de visites préventives (idempotent), horodatages toujours en UTC avec offset explicite, avertissements de configuration en production (SMTP, mentions légales).
**Interface** — pages Facturation, Planning hebdomadaire, Sécurité (QR MFA), Journal d'audit, mot de passe oublié/réinitialisation, champs fiscaux clients, pagination réelle (plus aucune liste tronquée à 100), ErrorBoundary, correction du crash `dateOnly` (écran blanc).
**Qualité** — 41 tests backend (SQLite et PostgreSQL 16), 12 tests frontend (Vitest), migration `0005` vérifiée (upgrade, `alembic check`, downgrade, upgrade), `npm ci` + lockfile, CI étendue.
**À connaître** — pas de timbre fiscal ni d'avoirs (factures annulées seulement) ; validation par un expert-comptable requise avant usage réel.

## 0.4.0 — Release candidate

- Ajout d'une gestion des agences pour une entreprise multi-sites.
- Sessions révocables, changement de mot de passe et durcissement de la protection Origin.
- Maintenance préventive reliée à la couverture d'équipements des contrats.
- Gestion du stock par agence et journal des mouvements.
- Unicité des références SKU par agence et pour le stock central, avec possibilité de réutiliser un SKU dans une autre agence.
- Consommation des pièces sur interventions avec contrôle de disponibilité.
- Pièces jointes privées avec vérification de type/signature et rapports PDF.
- Améliorations des interfaces de gestion clients, équipements, contrats, équipe, agences, stock et interventions.
- Ajout du profil Caddy TLS, sauvegarde/restauration et documentation de sécurité/exploitation/release.
- Clôture d’intervention imposée par le flux de rapport atomique ; clôture directe par changement de statut refusée.
- Mouvements de stock négatifs correctement enregistrés comme sorties.
- Login navigateur protégé contre le Login CSRF par contrôle strict de l’origine.
- Vite relevé en 8.3.8 et plugin React en 6.3.0 après analyse d’un avis critique ; serveur de développement limité à localhost par défaut.
- Images de déploiement actualisées : Nginx stable Alpine 3.24 et Caddy 2.11.9 Alpine. Le service Caddy est rattaché au réseau `profix` partagé avec le frontend dans l’overlay de production.
- Ajout des ressources GitHub (licence propriétaire de démonstration, templates de contribution et étude de cas portfolio).

## 0.1.0 — Socle initial

- Authentification et rôles.
- Clients, équipements, contrats, interventions et tableau de bord.
- API FastAPI, frontend React, PostgreSQL, migrations et Docker Compose.
