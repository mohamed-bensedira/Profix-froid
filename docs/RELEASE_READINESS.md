# Release readiness — ProFix Froid v1.0.0-rc1

## Décision actuelle

**Release candidate pour recette technique et pilote contrôlé. Pas encore autorisé à être déclaré production-ready.**

## Résultats obtenus dans l'environnement de création

- Backend : 55 tests pytest réussis sur SQLite et 55 sur PostgreSQL 16.2 ; `ruff` sans erreur.
- Migrations Alembic : upgrade `0001` → `0007` réussi sur PostgreSQL 16.2, downgrade/re-upgrade de `0007`, `alembic check` sans dérive.
- Frontend : `tsc` strict et build Vite 8.3.8 réussis, 16 tests Vitest 5.1.2 réussis, `npm audit` à 0 vulnérabilité, lockfile commité.
- Navigateur : génération des factures d’abonnement, prorata et absence de doublon vérifiés sur la base de développement.
- Docker : non exécuté (CLI Docker indisponible dans l'environnement).
- CI GitHub : fichier présent, mais workflow distant non exécuté.
- Audit de pénétration, validation terrain, test de restauration réel et test de charge : non exécutés.

## Gate 1 — Build et intégration

- [x] Dépendances npm installées et `frontend/package-lock.json` commité.
- [x] `npm run build` réussit avec TypeScript strict.
- [x] `npm audit` traité : 0 vulnérabilité (Vitest 5.1.2).
- [ ] Construire les images Docker.
- [ ] Démarrer Docker Compose avec PostgreSQL 16.
- [ ] Vérifier migration, health readiness et création du premier admin.
- [ ] Exécuter les parcours CRUD complets via API et navigateur.
- [x] Tests backend exécutés sur PostgreSQL 16.2, y compris le cloisonnement par agence.

## Gate 2 — Fonctionnalités commerciales

- [ ] Valider le calendrier, les visites préventives, les contrats couverts et les règles de service.
- [x] Devis et factures implémentés (numérotation, TVA, règlements, PDF, exports).
- [ ] Faire valider par un comptable la numérotation, les taxes et les mentions légales.
- [ ] Confirmer la gestion de documents, le stockage, les exports et la conservation.
- [x] Pagination sur les listes paginées (interventions, factures, devis, audit) et états de chargement/erreur.
- [ ] Vérifier le parcours technicien sur un téléphone réel.

## Gate 3 — Sécurité et exploitation

- [ ] Audit des permissions par rôle et agence sur toutes les routes.
- [x] Audit des dépendances Node (`npm audit` : 0 vulnérabilité).
- [ ] Audit des dépendances Python (`pip-audit`) hors CI.
- [ ] Analyse antivirus des fichiers.
- [x] MFA (TOTP) et réinitialisation de mot de passe par e-mail.
- [ ] Tests OWASP / test d'intrusion indépendant.
- [ ] Configurer TLS public, firewall et secrets de production.
- [ ] Sauvegarde vers un emplacement indépendant et chiffré.
- [ ] Test de restauration complet base + pièces jointes.
- [ ] Monitoring, alertes, logs et procédure d'incident.
- [ ] Test de charge et limites de ressources.

## Gate 4 — Validation métier et juridique

- [ ] 30 entretiens documentés avec des commerces / entreprises cibles.
- [ ] 5 clients pilotes payants ou engagements commerciaux fermes.
- [ ] 2 partenaires techniques qualifiés et vérifiés.
- [ ] Contrats, responsabilités, assurance, qualifications et obligations liées aux fluides frigorigènes revus par des professionnels locaux.
- [ ] Formalités CNRC et protection des données validées.
- [ ] Mesurer marge réelle, temps de réponse, réparations réussies au premier passage et renouvellement.

## Gate 5 — Déploiement et GitHub

- [ ] Vérifier qu'aucun secret, jeu de données personnel, fichier de sauvegarde ou base locale n'est versionné.
- [ ] Exécuter GitHub Actions sur la branche de livraison.
- [ ] Domaine DNS et certificat TLS valides.
- [ ] Health checks et restauration testés en staging.
- [ ] README, captures anonymisées, architecture et guide d'exploitation finalisés.
- [ ] Choix de licence et vérification du nom commercial effectués.

## Périmètre d'organisation

La version actuelle gère plusieurs agences d'une seule entreprise. Elle n'est pas un SaaS multi-entreprises. Ne pas ouvrir des sociétés indépendantes dans la même base avant une évolution multi-tenant avec isolation explicite et audit dédié.
