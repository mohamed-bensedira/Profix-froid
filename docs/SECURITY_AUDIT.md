# Revue de sécurité — ProFix Froid v1.0.0-rc1

## Portée

Revue statique ciblée du dépôt et tests automatisés réalisés dans l'environnement de création. Ce document **n'est pas** un audit de pénétration indépendant, une certification OWASP ni une validation juridique.

## Mise à jour de dépendances (11 décembre 2026)

La version initiale du dépôt utilisait Vite 6.0.5. La revue des avis publics a identifié GHSA-p4f5-76q4-ffq7, une vulnérabilité critique (CVSS 9.1) touchant Vite de 4.0 à 6.4.5 lorsque le serveur de développement est exposé au réseau. Vite est maintenant en 8.3.8 (corrigé à partir de 8.3.7) et `@vitejs/plugin-react` en 6.3.0.

La revue du 11 décembre 2026 a aussi traité les avis sur Vitest : pollution de prototype dans `tinypool` (critique) et lecture arbitraire de fichier dans `@vitest/mocker` (modérée). Vitest 3.2.7 ne corrige pas ces avis ; la version retenue est **Vitest 5.1.2**, compatible avec Vite 8. `npm audit` ne signale plus aucune vulnérabilité, le lockfile est commité et la CI exécute `npm audit --audit-level=high`.

Références : [GHSA-p4f5-76q4-ffq7](https://github.com/vitejs/vite/security/advisories/GHSA-p4f5-76q4-ffq7) (avis publié le 10 novembre 2026), [notes de version du plugin React](https://github.com/vitejs/vite-plugin-react/blob/main/packages/plugin-react/CHANGELOG.md).

## Contrôles présents

| Domaine | Contrôle implémenté | Preuve / limite |
|---|---|---|
| Mots de passe | Argon2 | Création et authentification couvertes par les tests API |
| Sessions | JWT `jti` + enregistrement serveur révocable | Test logout et révocation |
| Mot de passe | Changement avec mot de passe courant, révocation des sessions | Test de changement et reconnexion |
| Cookies | HttpOnly, SameSite Strict, Secure configurable | Production refuse `COOKIE_SECURE=false` |
| CSRF / Login CSRF | Login navigateur et requêtes d'écriture avec cookie exigent un Origin autorisé | Tests origine absente/refusée et origine autorisée |
| Autorisation | Rôles et vérifications d'agence sur les API métier | Test de cloisonnement client et stock |
| Validation | Schémas Pydantic, ORM SQLAlchemy | Tests de règles métier |
| Stock | Mise à jour atomique et journal de mouvements IN/OUT | Tests stock insuffisant, périmètre agence, historique et sortie négative |
| Fichiers | Types autorisés, signature de base, limite de taille, nom généré | Test upload et téléchargement authentifié |
| PDF | Échappement des textes dans le rapport | Test génération `%PDF-` |
| En-têtes | CSP, X-Content-Type-Options, frame, referrer, permissions, HSTS en prod | Vérification dans middleware/proxy |
| Débit | Limitations Nginx sur login et API | Configuration présente, charge réelle non mesurée |
| Secrets de production | Validation clé >= 48 caractères, cookie Secure et origines HTTPS | Test Settings |

## Risques et travaux obligatoires avant production ouverte

1. **Dépendances et SBOM :** le lockfile npm est commité et `npm audit` est propre ; exécuter `pip-audit`, générer un SBOM et suivre les alertes Dependabot.
2. **MFA :** implémentée en TOTP (RFC 6238, QR code, anti-rejeu) ; ajouter une politique de déploiement obligatoire pour les administrateurs et des codes de secours.
3. **Récupération de compte :** flux par e-mail à jeton unique, court et révocable, en place ; connecter un fournisseur SMTP fiable et tester l'envoi réel.
4. **Fichiers :** intégrer un antivirus / service d'analyse, définir la durée de conservation et surveiller l'espace disque.
5. **Stockage :** envisager un stockage objet privé, chiffré, versionné et sauvegardé pour les déploiements à plusieurs agences.
6. **Sessions :** ajouter une page de gestion des sessions et éventuellement une révocation par appareil ; surveiller la croissance de la table.
7. **Rate limiting :** la limitation actuelle Nginx est locale à chaque instance. Ajouter un limiteur distribué si plusieurs réplicas sont déployés.
8. **Audit métier :** enrichir le journal avec acteur, action, entité, avant/après, date et contexte ; définir une politique d'immutabilité et de rétention.
9. **PostgreSQL :** vérifier la configuration TLS, droits minimaux, chiffrement des sauvegardes, tests de restauration et mises à jour.
10. **Infrastructure :** revue des règles firewall, secrets runtime, durcissement des images, mises à jour, monitoring et procédure d'incident.
11. **Conformité :** valider la loi algérienne relative aux données personnelles, les formalités applicables et les contrats de sous-traitance avec un conseil local.
12. **Revue indépendante :** test d'intrusion et audit de configuration avant l'ouverture à des données clients sensibles.

## Modèle de menace à prendre en compte

- Vol d'identifiants ou session d'un compte administrateur.
- Utilisateur d'une agence essayant d'accéder aux clients, pièces ou documents d'une autre agence.
- Téléversement d'un fichier malveillant ou volumineux.
- Abus des endpoints de connexion, d'upload ou de génération PDF.
- Perte ou corruption de base de données / volume de fichiers.
- Fuite via logs, sauvegardes, captures de démonstration ou dépôt Git.
- Mauvaise configuration DNS/TLS/proxy ou exposition directe du port frontend.

## Décision sécurité

**État : contrôles fondamentaux présents, sécurité de préproduction à compléter.** Ne pas traiter les tests automatisés comme une preuve qu'aucune vulnérabilité n'existe.
