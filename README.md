# ProFix Froid

**Release candidate v1.0.0-rc1 — plateforme de gestion des opérations de maintenance frigorifique pour commerces professionnels.**

ProFix Froid aide une entreprise de maintenance à gérer ses clients professionnels, ses équipements, ses contrats, ses visites préventives, ses interventions, ses techniciens, ses pièces détachées et les preuves documentaires associées.

> **Statut honnête :** le dépôt contient un socle full-stack avancé. Les 55 tests backend passent sur SQLite et sur PostgreSQL 16.2, le build React et les 16 tests frontend passent, `npm audit` ne signale aucune vulnérabilité. Il s'agit d'une *release candidate*, pas d'une certification de production. Un démarrage Docker/Compose, les essais sur appareils physiques, un test de charge, un audit de pénétration, un test de restauration réel et un pilote commercial restent à effectuer.

## 1. Produit et marché cible

**Clients visés :** entreprises de maintenance frigorifique et équipes techniques qui interviennent auprès de boucheries, restaurants, boulangeries/pâtisseries, supérettes et petits établissements hôteliers.

**Utilisateurs :**

- Administrateur : configuration globale, utilisateurs et agences.
- Responsable d'agence : clients, équipements, contrats, planning, pièces et interventions de son agence.
- Technicien : interventions qui lui sont affectées, rapports, pièces consommées et pièces jointes.

Le logiciel outille l'activité de maintenance ; il ne remplace pas la compétence du technicien, ne délivre pas de certification réglementaire et ne garantit pas un délai d'intervention sans engagement opérationnel correspondant.

## 2. Fonctionnalités présentes dans le dépôt

### Gestion opérationnelle

- Authentification par cookie HttpOnly, mots de passe Argon2 et révocation serveur des sessions.
- Rôles administrateur, responsable et technicien ; contrôle d'accès côté API.
- Gestion des agences d'une même entreprise et cloisonnement des clients, utilisateurs, interventions et stocks par agence.
- Gestion et recherche des clients, des équipements et des contrats.
- Couverture d'un contrat par une sélection d'équipements.
- Génération idempotente d'interventions préventives à partir des contrats actifs.
- Facturation mensuelle des abonnements : un brouillon de facture par contrat actif et par mois, sans doublon (bouton dans Facturation, ou planificateur).
- Cycle de vie des interventions avec transitions contrôlées, affectation et historique.
- Clôture atomique avec diagnostic, travaux réalisés, montant et date.
- Gestion des pièces, stock par agence, mouvements audités et consommation sur intervention. Le même SKU peut être utilisé dans plusieurs agences, mais il reste unique dans chaque agence et dans le stock central.
- Téléversement privé de pièces jointes JPG, PNG, WEBP et PDF avec vérification de signature et limite de taille.
- Génération PDF du rapport d'intervention.
- Tableau de bord calculé depuis les données métier.
- Interface React/TypeScript en français, responsive et avec affichage monétaire DZD.

### Interface (v1.1)

- Identité visuelle « Cryo », page d'accueil publique, textes de 14 px minimum, contrastes AA.
- Thème sombre et thème clair, mémorisés dans le navigateur.
- Tableau de bord personnalisable : chaque section peut être masquée ou réaffichée.
- Animations discrètes (compteurs, entrées en fondu, givre de l'accueil), désactivées si le système demande moins de mouvement.
- Parcours mobile du technicien : cartes d'intervention, gros boutons d'action, barre de navigation en bas.
- Polices hébergées dans le projet (aucun appel à Google Fonts).
- Le code contient aussi MFA, réinitialisation par e-mail, devis, factures et exports (voir `backend/app/api`).

### Surveillance de température (v1.2)

- Chaque équipement peut avoir une plage `temp_min_c` / `temp_max_c`. Page **Surveillance** : dernier relevé, état (dans la plage / hors plage / sans relevé 24 h), courbe des 24 dernières heures.
- Un relevé hors plage crée **une seule** intervention urgente (« Alerte auto »), sans doublon tant qu'elle est ouverte, avec e-mail et entrée d'audit. Un relevé de plus de 2 h ne déclenche pas d'alerte.
- Deux sources : saisie manuelle dans l'interface, ou capteur / passerelle qui envoie `POST /api/v1/ingest/readings` avec l'en-tête `X-Device-Key` et le corps `{"value_c": -18.5}`. La clé est propre à l'équipement, affichée une seule fois, stockée hachée (SHA-256) ; la régénérer révoque l'ancienne.
- **Limite** : ProFix ne mesure rien lui-même ; il faut un capteur (ou des relevés manuels). Migration Alembic `0006` testée sur SQLite uniquement.

### Arabe et RTL (v1.2)

- Bouton FR/AR (barre du haut, accueil, connexion). Direction RTL, police IBM Plex Sans Arabic hébergée, chiffres latins.
- Dictionnaire dans `frontend/src/lib/ar.ts` ; un test (`i18n.test.ts`) échoue si une phrase passée à `tr()` n'est pas traduite.
- **Limites** : traduction non relue par un locuteur natif ; les messages d'erreur du serveur ne sont traduits que s'ils sont connus ; les données saisies (noms, adresses) restent telles quelles ; changer de langue recharge l'écran.

### Fondations techniques

- FastAPI, SQLAlchemy 2, Pydantic 2 et Alembic.
- PostgreSQL 16 dans Docker ; SQLite utilisé pour certains tests locaux.
- React 18, TypeScript et Vite 8.3.8 (version corrigée par rapport à l’avis GHSA publié le 10 novembre 2026).
- Docker Compose, Nginx stable Alpine et profil de déploiement TLS Caddy 2.11.9.
- Workflows GitHub Actions, scripts de sauvegarde et restauration PostgreSQL/fichiers privés.

## 3. Limites fonctionnelles connues

La release candidate n'inclut pas encore :

- Paiement en ligne, portefeuille ou encaissement pour compte de tiers.
- Notifications SMS, WhatsApp, e-mail ou push réellement connectées.
- Portail autonome pour les clients finaux.
- Signature électronique juridiquement qualifiée.
- Application mobile native ou mode hors ligne.
- Stockage objet externe (S3 compatible) ; les pièces jointes sont conservées sur le volume privé du serveur.
- Multi-entreprises SaaS : les agences sont des unités d'une même entreprise. Pour plusieurs sociétés indépendantes, utiliser des déploiements séparés jusqu'à l'implémentation et l'audit d'un vrai `tenant_id`.
- Gestion complète des SLA, pénalités contractuelles, achats fournisseurs, commandes et retours.
- Planificateur intégré au processus API et désactivé par défaut (`SCHEDULER_ENABLED=false`) ; sans ordonnanceur externe, la génération préventive et la facturation d'abonnement se déclenchent par action API.

Les listes paginées côté API (interventions, factures, devis, journal d'audit) exposent des contrôles de page ; les listes de référentiel (clients, équipements, contrats, pièces) sont chargées en entier. Le verrouillage du transfert inter-agences d’une référence évite les changements d’affectation non tracés ; un workflow dédié de transfert physique de stock reste à développer. Les limites d'affichage actuelles doivent être prises en compte pour les gros comptes.

## 4. Architecture

```text
Internet
   |
Caddy (TLS automatique, uniquement dans le profil production)
   |
Nginx (SPA React, reverse proxy /api, limitations de débit)
   |
FastAPI (authentification, autorisations, règles métier)
   |
SQLAlchemy 2 + Alembic
   |
PostgreSQL 16

Volumes persistants : PostgreSQL /data/uploads / Caddy
```

Les données d'exploitation sont rattachées à une agence via le client, l'utilisateur ou le stock. Les responsables et techniciens sont limités à leur agence par l'API. L'administrateur a une vue transversale de l'entreprise.

## 5. Démarrage local avec Docker

Prérequis : Docker Engine et le plugin Docker Compose.

```bash
cp .env.example .env
```

Dans `.env`, définissez au minimum `POSTGRES_PASSWORD` et `SECRET_KEY` avec des valeurs uniques et aléatoires. Pour le développement local, gardez `APP_ENV=development`, `COOKIE_SECURE=false` et une origine locale exacte dans `ALLOWED_ORIGINS`.

```bash
docker compose up --build -d

docker compose exec backend python -m scripts.create_admin \
  --email admin@profix.dz \
  --name "Administrateur ProFix"
```

Accès local : `http://localhost:8080`.

En développement, OpenAPI est disponible sur `http://localhost:8080/api/docs`. Elle est désactivée en production.

```bash
docker compose logs -f --tail=150
docker compose down
```

**Attention :** `docker compose down -v` supprime également les volumes de données.

## 6. Déploiement public avec TLS

Conditions préalables : un serveur Linux maintenu, un domaine dont les enregistrements DNS pointent vers ce serveur, les ports TCP 80/443 accessibles, Docker installé, et une procédure de sauvegarde hors serveur.

Dans `.env`, définissez des valeurs propres à la production :

```dotenv
APP_ENV=production
APP_PORT=127.0.0.1:8080
DOMAIN=app.votre-domaine.dz
POSTGRES_PASSWORD=<secret-long-aleatoire>
SECRET_KEY=<secret-aleatoire-d-au-moins-48-caracteres>
COOKIE_SECURE=true
ALLOWED_ORIGINS=https://app.votre-domaine.dz
```

Ne mettez pas les chevrons ci-dessus dans les valeurs réelles. N'utilisez pas les valeurs de démonstration.

Démarrage avec le reverse proxy Caddy :

```bash
docker compose -f docker-compose.yml -f docker-compose.production.yml config
docker compose -f docker-compose.yml -f docker-compose.production.yml up --build -d

docker compose exec backend python -m scripts.create_admin \
  --email admin@votre-domaine.dz \
  --name "Administrateur ProFix"
```

Caddy demande automatiquement un certificat TLS au fournisseur ACME lorsque le DNS et les ports sont correctement configurés. Contrôlez ensuite :

- `https://app.votre-domaine.dz/`
- `https://app.votre-domaine.dz/health/ready`
- la création d'un client, d'un équipement, d'un contrat et d'une intervention depuis un navigateur.

Le déploiement ci-dessus est une procédure documentée ; il n'a pas été exécuté depuis l'environnement de création de cette archive.

## 7. Développement local sans Docker

Python 3.12+ recommandé ; PostgreSQL est requis pour reproduire la configuration de production.

```bash
cd backend
python -m venv .venv
# Windows : .venv\\Scripts\\activate
# Linux/macOS : source .venv/bin/activate
pip install -e ".[dev]"
```

Définissez `DATABASE_URL`, `SECRET_KEY`, `APP_ENV=development`, `COOKIE_SECURE=false` et `ALLOWED_ORIGINS=http://localhost:5173` dans l'environnement.

```bash
alembic upgrade head
python -m scripts.create_admin --email admin@profix.dz --name "Administrateur ProFix"
uvicorn app.main:app --reload --port 8000
```

Dans un autre terminal :

```bash
cd frontend
npm install
npm run dev
```

Vite utilise `http://localhost:5173` et transmet `/api` à `http://localhost:8000`.

## 8. Tests et contrôles

Backend :

```bash
cd backend
pip install -e ".[dev]"
pytest -q
alembic upgrade head
alembic check
```

Frontend :

```bash
cd frontend
npm install
npm test
npm run build
npm audit --audit-level=high
```

La CI GitHub exécute le lint/test backend, les migrations, le build frontend et la construction des images. Le résultat effectif du workflow doit être contrôlé dans l'onglet **Actions** du dépôt après publication.

## 9. Sauvegarde et restauration

Les scripts Bash sont destinés à un hôte Linux disposant de Docker Compose, `tar`, `sha256sum` et `realpath` :

```bash
chmod +x scripts/backup.sh scripts/restore.sh
./scripts/backup.sh
```

La restauration remplace les données de l'environnement courant et demande une confirmation explicite :

```bash
./scripts/restore.sh backups/profix-db-<timestamp>.dump backups/profix-uploads-<timestamp>.tar.gz
```

Copiez les sauvegardes vers un emplacement indépendant, idéalement chiffré et hors du serveur. Une sauvegarde n'est considérée fiable qu'après un test de restauration isolé ; ce test n'a pas encore été réalisé dans l'environnement de création.

## 10. Sécurité et données

Contrôles actuellement implémentés : Argon2, cookies HttpOnly/SameSite, sessions serveur révocables, protection Origin pour les écritures par cookie, règles d'accès par rôle/agence, validation Pydantic, requêtes ORM paramétrées, limites Nginx, headers de sécurité, fichiers privés avec clés générées côté serveur, contrôle de signature/type et journal des transitions et mouvements de stock.

La MFA TOTP et la réinitialisation de mot de passe par e-mail sont implémentées ; l'envoi réel dépend d'un serveur SMTP configuré.

À traiter avant production avec données réelles : analyse antivirus des fichiers, stockage objet privé et sauvegardé, rotation des secrets, tests de restauration, journal d'audit centralisé, politique de conservation/suppression, tests de pénétration indépendants, tests de charge, procédure d'incident, conformité algérienne des données personnelles et validation des responsabilités de maintenance.

## 11. Dépôt GitHub et portfolio

Avant de publier :

1. Vérifier qu'aucun `.env`, dump, base locale, fichier client ou clé ne figure dans Git.
2. Remplacer les données de démonstration par des captures anonymisées.
3. Exécuter la CI sur GitHub et corriger les échecs.
4. Choisir une licence après avoir vérifié les droits sur le nom, le logo, les dépendances et le code.
5. Ajouter une démonstration hébergée seulement après recette et revue de sécurité.

Le nom **ProFix Froid** reste provisoire et doit faire l'objet d'une recherche de disponibilité de marque et de nom commercial.

## 12. Documents du projet

- `docs/PRODUCT_SPEC.md` : périmètre fonctionnel.
- `docs/ARCHITECTURE.md` : architecture et limites d'isolation.
- `docs/SECURITY_AUDIT.md` : contrôles, tests et risques résiduels.
- `docs/QA_STATUS.md` : résultats réellement obtenus.
- `docs/RELEASE_READINESS.md` : critères de décision de mise en production.
- `docs/FINAL_AUDIT.md` : audit final, contrôles vérifiés et limites de la release candidate.
- `docs/OPERATIONS.md` : exploitation, déploiement, sauvegarde et restauration.
- `docs/COMMERCIAL_PILOT.md` : validation terrain et pilote payant.

---

**Release v1.0.0-rc1 — candidat à la recette technique et au pilote, pas encore certifié production.**


## Portfolio et contribution

- Étude de cas portfolio : [`docs/PORTFOLIO_CASE_STUDY.md`](docs/PORTFOLIO_CASE_STUDY.md)
- Architecture : [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md)
- Audit sécurité : [`docs/SECURITY_AUDIT.md`](docs/SECURITY_AUDIT.md)
- État QA : [`docs/QA_STATUS.md`](docs/QA_STATUS.md)
- Prérequis de release : [`docs/RELEASE_READINESS.md`](docs/RELEASE_READINESS.md)
- Audit final de livraison : [`docs/FINAL_AUDIT.md`](docs/FINAL_AUDIT.md)
- Exploitation et sauvegardes : [`docs/OPERATIONS.md`](docs/OPERATIONS.md)

## Licence

Le dépôt porte un avis propriétaire de démonstration ; le détenteur des droits et les modalités de licence commerciale doivent être confirmés avant toute publication ou commercialisation. Voir [`LICENSE`](LICENSE).
