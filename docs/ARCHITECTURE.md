# Architecture — ProFix Froid v1.0.0-rc1

## Objectif

Plateforme web de gestion des opérations d'une entreprise de maintenance frigorifique : clients, actifs techniques, contrats, visites préventives, interventions, techniciens, pièces et preuves d'exécution.

## Composants

- React + TypeScript + Vite : interface utilisateur.
- Nginx : distribution SPA, proxy API, limites de débit et en-têtes navigateur.
- FastAPI : API métier, authentification, contrôle d'accès et génération documentaire.
- SQLAlchemy 2 : persistance et requêtes paramétrées.
- Alembic : historique des migrations.
- PostgreSQL 16 : base de données cible de production.
- Volume privé Docker : fichiers joints d'intervention.
- Caddy : terminaison TLS automatique dans le profil de production.

## Périmètre organisationnel

Cette version prend en charge **une entreprise avec plusieurs agences/branches**. `Branch` représente une agence opérationnelle. Les administrateurs ont une vue centrale ; les responsables et techniciens sont rattachés à une agence. Les clients sont rattachés à une agence, les équipements et contrats sont rattachés au client, et les interventions reprennent le périmètre du client. Le stock est rattaché à une agence ; un stock central (`branch_id = NULL`) n'est visible et administrable que par un administrateur. Le SKU est unique dans chaque agence et dans le stock central, mais peut être réutilisé dans deux agences différentes. Un changement direct d'agence d'une référence existante est bloqué pour éviter un transfert non journalisé.

Cette structure **n'est pas un SaaS multi-entreprises**. Il n'existe pas de `tenant_id` et aucun cloisonnement entre sociétés indépendantes ne peut être revendiqué. Plusieurs clients entreprises indépendants doivent recevoir des déploiements séparés jusqu'à la conception d'un véritable modèle multi-tenant.

## Principales entités

- `User`, `AuthSession`, `Branch`
- `Customer`, `Equipment`, `ServiceContract`, `contract_equipment`
- `Intervention`, `InterventionLog`
- `Part`, `PartStockMovement`, `InterventionPart`
- `InterventionAttachment`

## Principes de sécurité

- Session JWT stockée dans cookie HttpOnly ; session associée à un `jti` révocable en base.
- Hachage Argon2 des mots de passe.
- Vérification d'activité du compte et de l'agence lors de l'authentification.
- Vérification des rôles et du périmètre agence côté API.
- Vérification Origin obligatoire pour les opérations d'écriture authentifiées par cookie.
- Validation Pydantic et ORM SQLAlchemy.
- Fichiers non servis depuis un répertoire public ; téléchargement après contrôle d'accès.

## Flux d'une intervention

1. Demande créée pour un client et, si applicable, un équipement.
2. Un technicien de la même agence est affecté et une date est planifiée.
3. La transition vers `scheduled` exige technicien et date.
4. Le technicien démarre l'intervention (`in_progress`).
5. Il peut ajouter des pièces consommées, documents et rapport.
6. La clôture enregistre diagnostic, travaux, montant, horodatage et journal de statut dans une transaction.
7. Un rapport PDF peut être téléchargé selon le périmètre utilisateur.

## Maintenance préventive

Un contrat actif couvre un ou plusieurs équipements du client. Une action API génère les visites sur un horizon limité ; une contrainte d'unicité et un contrôle existant empêchent les doublons pour contrat/équipement/date.

Une boucle asynchrone (`scheduler_loop`) génère les visites et les brouillons de facture d'abonnement à intervalle régulier. Elle est désactivée par défaut (`SCHEDULER_ENABLED=false`) et s'exécute dans le processus API ; un ordonnanceur externe ou une tâche dédiée reste préférable pour une production à plusieurs instances.

## Facturation d'abonnement

Un contrat actif produit un brouillon de facture par mois. Le loyer est calculé au prorata des jours couverts pour le mois de début et le mois de fin (`ROUND_HALF_UP`, quantité 1). Un index unique partiel `uq_invoice_contract_period` (`contract_id`, `period_start`, `status <> 'cancelled'`) bloque les doublons. L'aperçu et la génération utilisent la même fonction de calcul.

## Stock

Chaque référence appartient à une agence, sauf stock central administrateur. Chaque création initiale, ajustement et consommation crée un mouvement. La consommation sur intervention met à jour le stock et l'usage d'intervention dans une transaction.

## Fichiers

Formats autorisés : JPEG, PNG, WEBP et PDF. Limite configurable (8 Mo par défaut, maximum paramétrable 25 Mo). Le backend vérifie le type déclaré et une signature binaire de base, utilise un nom de stockage aléatoire et conserve le fichier dans le volume privé. La validation de signature n'est pas une analyse antivirus ; celle-ci reste à intégrer avant une production fortement exposée.

## Surveillance de température

Chaque équipement peut porter une plage `temp_min_c` / `temp_max_c`. Un relevé est reçu par saisie manuelle ou par `POST /api/v1/ingest/readings` avec l'en-tête `X-Device-Key`. Un relevé hors plage et de moins de 2 h crée une seule intervention urgente tant qu'elle est ouverte. La clé de l'équipement est stockée hachée (SHA-256).

## Langues

L'interface est en français, avec une version arabe et une direction RTL. Les phrases passées à `tr()` sont dans `frontend/src/lib/ar.ts` ; un test échoue si une phrase n'est pas traduite ou si les variables `{n}` diffèrent.

## Limites et extensions

- Pas de `tenant_id` multi-sociétés.
- Pas de stockage objet externe, réplication ni antivirus de fichiers.
- Pas de paiement en ligne, portail client, notifications externes réellement connectées, signature qualifiée.
- Planificateur intégré au processus API, sans file de messages ni exécution distribuée.
- Pas de mode hors ligne ou application native.
- L'observabilité reste à connecter à une plateforme de supervision.
