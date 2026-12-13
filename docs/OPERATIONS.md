# Exploitation — ProFix Froid

## Environnement local

1. Copier `.env.example` vers `.env`.
2. Remplacer les secrets avec des valeurs générées aléatoirement.
3. Conserver `APP_ENV=development`, `COOKIE_SECURE=false` et l'origine locale.
4. Démarrer `docker compose up --build -d`.
5. Créer le premier administrateur via `scripts.create_admin`.
6. Vérifier `/health/live` et `/health/ready`.

## Production

1. Préparer un serveur Linux à jour, un domaine DNS pointant vers le serveur, les ports 80/443 et un firewall.
2. Définir dans `.env` `APP_ENV=production`, `COOKIE_SECURE=true`, `ALLOWED_ORIGINS=https://<domaine>`, une `SECRET_KEY` aléatoire d'au moins 48 caractères et un mot de passe PostgreSQL distinct.
3. Limiter l'exposition du service frontend au loopback : `APP_PORT=127.0.0.1:8080`.
4. Vérifier la configuration fusionnée :

```bash
docker compose -f docker-compose.yml -f docker-compose.production.yml config
```

5. Démarrer :

```bash
docker compose -f docker-compose.yml -f docker-compose.production.yml up --build -d
```

6. Créer le compte administrateur, vérifier TLS, readiness, les logs et les principaux parcours métier.

Caddy ne peut obtenir un certificat public que si le DNS, le routage et les ports 80/443 sont correctement configurés.

## Sauvegarde

Exécuter depuis le dépôt sur l'hôte :

```bash
./scripts/backup.sh
```

Le script sauvegarde PostgreSQL au format custom et le volume de fichiers joints, puis produit des sommes SHA-256. Copier immédiatement les sauvegardes hors du serveur et appliquer un chiffrement au repos adapté.

## Restauration

La restauration est destructive. Elle arrête l'application, restaure la base et le volume des uploads puis redémarre les services :

```bash
./scripts/restore.sh <dump-postgres> <archive-uploads>
```

Confirmer uniquement après vérification de l'environnement et des fichiers. Restaurer d'abord dans un environnement isolé lors des répétitions. Vérifier ensuite `/health/ready`, les comptes d'accès, les documents et les parcours métier.

## Gestion courante

- Consulter les logs : `docker compose logs -f --tail=150`.
- État : `docker compose ps`.
- Migration : `docker compose exec backend alembic upgrade head`.
- Ne jamais faire de `down -v` sans décision formelle de destruction des données.
- Ne jamais exposer PostgreSQL ou le répertoire d'uploads publiquement.
- Documenter rotation de secrets, mise à jour des images, capacité disque et calendrier de sauvegarde.
- Définir un responsable de gestion des incidents et un contact d'escalade.

## Réglages PostgreSQL de production

Le pool de connexions est réglé par l'environnement :

| Variable | Défaut | Rôle |
|---|---|---|
| `DB_POOL_SIZE` | 5 | connexions gardées ouvertes par instance |
| `DB_MAX_OVERFLOW` | 10 | connexions supplémentaires en pic |
| `DB_POOL_TIMEOUT` | 30 | secondes d'attente avant erreur |
| `DB_POOL_RECYCLE` | 1800 | recyclage d'une connexion (secondes) |

Règle : `(DB_POOL_SIZE + DB_MAX_OVERFLOW) × nombre d'instances API` doit rester sous `max_connections` de PostgreSQL, avec une marge pour l'administration.

Paramètres serveur conseillés pour un serveur de 8 Go dédié à ProFix :

```ini
shared_buffers = 2GB
effective_cache_size = 6GB
work_mem = 16MB
maintenance_work_mem = 256MB
max_connections = 100
random_page_cost = 1.1
log_min_duration_statement = 500ms
```

Sauvegarde automatique quotidienne, à conserver hors du serveur :

```cron
15 2 * * * cd /srv/profix-froid && ./scripts/backup.sh >> /var/log/profix-backup.log 2>&1
```

Vérifier chaque semaine que le fichier `.dump` du jour existe et que sa taille est proche des précédentes. Tester une restauration par mois dans un environnement isolé.

## Supervision

À surveiller au minimum :

- `/health/live` et `/health/ready` (réponse 200).
- Espace disque : volume PostgreSQL, volume des fichiers joints, journaux.
- Mémoire et CPU des conteneurs `backend`, `db`, `frontend`.
- Nombre de connexions PostgreSQL actives.
- Erreurs HTTP 5xx et temps de réponse de l'API.
- Échecs de connexion et verrouillages de compte (journal d'audit).
- Réussite de la sauvegarde de la nuit.

Sans plateforme externe, vérifier ces points chaque jour. Brancher ensuite un service de supervision (Uptime Kuma, Grafana, Better Stack) sur `/health/ready` et sur le journal des erreurs.

## Incident

1. Constater : noter l'heure, l'écran ou l'appel API, le compte concerné.
2. Isoler : si nécessaire, arrêter l'API (`docker compose stop backend`) sans toucher à la base.
3. Conserver les preuves : `docker compose logs --tail=500 > incident.log`, copier le journal d'audit.
4. Si un compte est suspect : le désactiver depuis l'interface Équipe, révoquer ses sessions, changer son mot de passe.
5. Si un secret est exposé : changer `SECRET_KEY`, redémarrer, reconnecter tout le monde ; changer le mot de passe PostgreSQL.
6. Restaurer seulement après sauvegarde de l'état actuel.
7. Écrire un compte rendu : cause, effet, correction, action pour éviter le retour.

## Rotation des secrets

- `SECRET_KEY` : chaque fuite ou chaque départ d'un administrateur. Toutes les sessions sont invalidées.
- `POSTGRES_PASSWORD` : chaque départ d'un administrateur, ou au moins une fois par an. Mettre à jour `.env` puis recréer le conteneur `db` et `backend`.
- `SMTP_PASSWORD` : selon le fournisseur, au moins une fois par an.
- Clés de capteur (`X-Device-Key`) : régénérables depuis la page Surveillance, une par équipement.
- Ne jamais écrire un secret dans un fichier versionné, une capture ou un ticket.

## Conservation des données

- Factures et règlements : conserver selon l'obligation comptable locale (à confirmer avec le comptable).
- Photos et documents d'intervention : définir une durée (par exemple 5 ans) et supprimer au-delà.
- Journaux applicatifs : 90 jours minimum, 1 an pour les actions sensibles.
- Suppression d'un client : archiver d'abord les documents comptables liés.

## Limites actuelles

Les scripts n'ont pas été exécutés sur une vraie stack Docker. En revanche, la sauvegarde et la restauration PostgreSQL ont été testées sur PostgreSQL 16.2 dans l'environnement de création : dump de la base migrée, restauration dans une base neuve, 23 tables et version Alembic `0007` retrouvées. Les backups ne sont pas automatiquement envoyés vers un stockage externe. Le monitoring applicatif n'est pas intégré à une plateforme externe.

Test de charge : `python scripts/loadtest.py --password '…'` ouvre une session et mesure le débit et la latence. Les chiffres obtenus dépendent de la machine ; ils servent de référence, pas de garantie.

Mesure du 12 décembre 2026, sur la VM de développement : PostgreSQL 16.2, 400 clients, 800 interventions, 1 processus Uvicorn, pool `5 + 10`.

| Clients simultanés | Débit | p50 | p95 | p99 | Erreurs |
|---|---|---|---|---|---|
| 10 | 104 req/s | 85 ms | 166 ms | 214 ms | 0 % |
| 25 | 80 req/s | 233 ms | 737 ms | 933 ms | 0 % |

Lecture : l’API tient sans erreur dans les deux cas. Au-delà de 15 requêtes simultanées, le débit baisse : le pool (15 connexions) et le processus unique saturent. Pour plus de charge, augmenter `DB_POOL_SIZE`, ajouter des processus Uvicorn ou des instances, et refaire la mesure sur le serveur réel.

## v1.0 — points d'exploitation
- Renseigner `PUBLIC_BASE_URL` (https), `SMTP_*` et `COMPANY_*` dans `.env` ; l'API journalise un avertissement au démarrage s'ils manquent.
- Les factures émises sont des pièces comptables : incluez la base PostgreSQL dans la sauvegarde quotidienne (`scripts/backup.sh`) et testez la restauration.
- Le planificateur tourne dans le processus API : n'exécutez qu'une instance avec `SCHEDULER_ENABLED=true` (la génération est idempotente, mais inutile en double).
