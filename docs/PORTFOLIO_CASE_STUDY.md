# ProFix Froid — étude de cas portfolio

## Présentation

ProFix Froid est une plateforme web de gestion des opérations de maintenance frigorifique destinée aux entreprises qui interviennent auprès de commerces alimentaires et d'établissements professionnels.

Le produit organise les clients, les équipements, les contrats de maintenance, les interventions, les techniciens, les pièces détachées, les mouvements de stock et les comptes rendus d'intervention.

## Problème métier

Dans une activité de maintenance, les informations peuvent être dispersées entre appels, messages, documents papier et fichiers indépendants. Cette fragmentation rend plus difficiles le suivi des équipements, la préparation des visites, la coordination des techniciens, la traçabilité des pièces consommées et la consultation de l'historique client.

ProFix Froid centralise ces opérations dans un outil partagé et applique les règles d'accès par rôle et par agence.

## Utilisateurs

- Administrateur : supervision transversale de l'entreprise et gestion des agences.
- Responsable d'agence : gestion des clients, contrats, équipements, techniciens, interventions et stock de son agence.
- Technicien : consultation et exécution des interventions qui lui sont affectées, compte rendu, pièces consommées et pièces jointes.

## Fonctionnalités présentes dans la release candidate

- Authentification par cookies HttpOnly, hashage Argon2 et révocation des sessions côté serveur.
- Gestion des agences d'une même entreprise et filtrage des données par agence.
- Gestion des clients, équipements et contrats.
- Association des équipements couverts aux contrats.
- Génération idempotente des visites préventives.
- Cycle de vie des interventions et journal des changements de statut.
- Clôture atomique via un rapport technique obligatoire.
- Gestion du stock par agence, historique d'entrées/sorties et pièces consommées par intervention.
- Téléversement privé de pièces jointes et génération de rapports PDF.
- Dashboard opérationnel et interface web responsive en français.

## Architecture technique

- Frontend : React 18, TypeScript, Vite 8, Tailwind CSS.
- Backend : FastAPI, Pydantic, SQLAlchemy.
- Données : PostgreSQL 16 et migrations Alembic.
- Livraison : Docker Compose, Nginx, Caddy pour TLS, GitHub Actions.
- Langues : français et arabe, interface responsive, thème clair et sombre.

## Sécurité et qualité

La release candidate contient des contrôles de rôle et de périmètre d'agence, des sessions révocables, des protections Origin/CSRF, des validations de fichiers, des limites de téléversement, des en-têtes de sécurité, une limitation de débit Nginx, l'authentification à deux facteurs (TOTP), la réinitialisation de mot de passe par e-mail et des scripts de sauvegarde/restauration.

55 tests backend automatisés passent sur SQLite et sur PostgreSQL 16.2, 16 tests frontend passent, et `npm audit` ne signale aucune vulnérabilité. Les migrations 0001 à 0007 ont été appliquées, rétrogradées puis réappliquées avec succès sur PostgreSQL 16.2, et `alembic check` ne détecte pas de dérive. La sauvegarde et la restauration ont été testées dans une base neuve.

## Limites et transparence

La version présentée est une release candidate, pas une production certifiée. Le build frontend, les tests PostgreSQL réels, le démarrage Docker, les tests end-to-end navigateur, le test de restauration en situation réelle, le test de charge, l'audit de pénétration et le pilote client restent à réaliser dans leurs environnements respectifs.

La version actuelle gère plusieurs agences au sein d'une seule entreprise. Elle ne fournit pas encore d'isolation SaaS entre plusieurs entreprises indépendantes.

Le paiement en ligne, les notifications externes, le portail client et le mode multi-entreprises (SaaS) ne sont pas disponibles.

Les devis, les factures, les abonnements et les PDF sont disponibles.

## Captures disponibles

Les captures sont dans `docs/screenshots/` : dashboard clair et sombre, dashboard personnalisé, accueil sombre, accueil mobile, clients et factures en arabe, facturation mobile, facture au prorata.

Toutes les données affichées sont des données de démonstration.

## Comment publier la nouvelle version

1. **Dépôt GitHub** : pousser le dossier du projet. Le README, la CI et l'historique servent de preuve de travail. C'est le lien le plus utile pour un recruteur.
2. **Téléchargement du ZIP** : déposer `profix-froid-v1.0.0-rc1.zip` sur le portfolio ou sur un lien de partage. Ajouter la date et le numéro de version.
3. **Démo en ligne** : elle demande un serveur avec Docker et un domaine. Sans serveur, ne pas afficher de lien de démo. Un lien mort fait plus de mal que pas de lien.

Ne pas mélanger l'ancienne et la nouvelle version sur la même page. Remplacer le texte, les chiffres et les captures par ceux de la version courante. Indiquer la version et la date.
