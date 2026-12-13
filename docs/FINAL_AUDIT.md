# Audit final de livraison — ProFix Froid v1.0.0-rc1

**Décision : release candidate pour recette technique et pilote contrôlé. Cette version n’est pas certifiée production et ne doit pas être présentée comme « 100 % prête » avant la clôture des contrôles externes listés ci-dessous.**

## Périmètre livré

- API FastAPI, authentification, rôles et sessions révocables.
- Gestion multi-agences au sein d’une seule entreprise ; périmètre d’accès agence vérifié sur les ressources couvertes par les tests.
- Clients, équipements, contrats et couverture des équipements par contrat.
- Interventions, transitions contrôlées, rapport de clôture atomique et PDF.
- Génération idempotente des interventions de maintenance préventive.
- Stock central / stock par agence, mouvements entrée-sortie, consommation sur intervention et historique.
- Pièces jointes privées avec contrôle du type/signature, taille et droits d’accès.
- Interface React / TypeScript en français, conteneurs Docker, Nginx et overlay Caddy TLS.
- Migrations Alembic, CI GitHub, Dependabot, guides de sécurité, d’exploitation, de contribution et portfolio.

## Vérifications réalisées dans l’environnement de création

| Contrôle | Résultat |
|---|---|
| Tests backend pytest sur SQLite | 55 réussis |
| Tests backend pytest sur PostgreSQL 16.2 | 55 réussis |
| Lint backend | `ruff check` sans erreur |
| Migrations Alembic 0001–0007 | Upgrade réussi sur PostgreSQL 16.2 |
| Migration 0007 | Downgrade vers 0006 puis upgrade réussi |
| Dérive du schéma (`alembic check`) | Aucune opération manquante |
| Type-check et build frontend | `tsc` strict et Vite 8.3.8 : réussis |
| Tests frontend | 16 tests Vitest 5.1.2 réussis |
| Audit des dépendances npm | 0 vulnérabilité |
| Syntaxe Bash backup/restore | Réussie |
| Parsing YAML Compose/CI/Dependabot | Réussi avec PyYAML ; pas un `docker compose config` |

Une faiblesse d’intégration a été détectée pendant la revue : Caddy n’était pas attaché au réseau Docker `profix` partagé avec le frontend. Le fichier `docker-compose.production.yml` est corrigé. Le démarrage effectif reste à vérifier sur Docker.

## Contrôles encore obligatoires avant production

1. Exécuter `docker compose config`, construire et démarrer les conteneurs avec PostgreSQL 16, puis vérifier health checks, migrations et création du premier administrateur. Docker CLI n’était pas disponible ici.
2. Exécuter les parcours E2E dans un navigateur, les essais responsive sur appareils physiques et les tests de charge. Les tests d’intégration backend passent déjà sur PostgreSQL 16.2.
4. Tester en conditions réelles les sauvegardes et la restauration de la base et des pièces jointes ; externaliser et chiffrer les sauvegardes.
5. Faire un audit des permissions sur toutes les routes, un audit de dépendances Python (`pip-audit`) et un test d’intrusion indépendant. La MFA, la récupération de compte et `npm audit` sont en place ; l’analyse antivirus des fichiers reste à intégrer.
6. Configurer le domaine, DNS, TLS, firewall, secrets de production, monitoring et alertes sur un serveur maintenu.
7. Valider avec un conseil local les formalités CNRC, les contrats, les assurances, les obligations professionnelles/environnementales liées au froid et les obligations relatives aux données personnelles.
8. Réaliser le pilote commercial : entretiens, clients pilotes payants, techniciens partenaires, mesure des marges, délais et renouvellements.

## Limites de périmètre à ne pas masquer

- Le modèle livré supporte plusieurs agences d’une même entreprise. Il ne constitue pas encore un SaaS multi-entreprises avec `tenant_id` et isolation inter-tenant.
- Le déploiement multi-agences doit utiliser le périmètre agence et des comptes configurés par administrateur ; les tests PostgreSQL multi-agences restent à réaliser.
- Un calendrier visuel avancé, les notifications externes (SMS, WhatsApp), le portail libre-service client et l’application mobile native ne sont pas inclus. Les règles fiscales et les avoirs restent à valider avec un comptable.
- L’existence de l’interface et de l’API ne prouve pas la validation de l’ensemble des workflows dans un navigateur ou avec de vrais clients.

## Commandes de recette à exécuter sur un hôte de développement

```bash
cd frontend
npm install
npm run build
npm audit --audit-level=high

cd ..
cp .env.example .env
# Remplacer les secrets et définir les paramètres de production/staging.
docker compose -f docker-compose.yml -f docker-compose.production.yml config
docker compose -f docker-compose.yml -f docker-compose.production.yml up --build -d

docker compose ps
docker compose logs --tail=150
```

**Règle de release :** ne passer de « release candidate » à « production » qu’après preuve archivée de la réussite de chaque gate de `docs/RELEASE_READINESS.md`.
