# QA status — v1.0.0-rc1

## Vérifié (exécuté le 11 décembre 2026)

- Backend : **55 tests `pytest` OK sur SQLite et sur PostgreSQL 16.2** ; `ruff` sans erreur.
- Migrations : upgrade `0001` → `0007` sur PostgreSQL 16.2, downgrade `0007` → `0006` puis nouvel upgrade, `alembic check` sans dérive.
- Frontend : `tsc` strict sans erreur, **16 tests Vitest 5.1.2 OK**, build de production Vite OK, `npm audit` **0 vulnérabilité**.
- Traductions arabes : les 5 phrases de facturation d’abonnement sont couvertes ; le test `i18n.test.ts` passe.
- Navigateur : génération des brouillons d’abonnement, refus de doublon, montant au prorata et mention des jours vérifiés sur la base de développement.

## Non vérifié ici (à faire de votre côté)

- `docker compose build/up` : Docker n’est pas disponible dans l’environnement de livraison. La CI GitHub le valide au premier push.
- Première exécution de la CI GitHub Actions.
- Envoi réel d’e-mails (SMTP à configurer ; sans SMTP les e-mails sont écrits dans les logs).
- Test d’intrusion externe, test de charge, pilote chez un vrai client.
- Validation comptable/fiscale : TVA, mentions légales, timbre fiscal (non implémenté), avoirs (non implémentés).
- Conformité loi 18-07 (données personnelles) : démarches ANPDP à votre charge.
