# Contribuer à ProFix Froid

## Pré-requis

- Python 3.12+
- Node.js 22.14+ et npm 10.9+
- PostgreSQL 16 ou Docker Compose

## Workflow backend

```bash
cd backend
pip install -e ".[dev]"
pytest -q
alembic upgrade head
alembic check
ruff check app scripts migrations tests
```

## Workflow frontend

```bash
cd frontend
npm install
npm run typecheck
npm run build
```

Générez et versionnez `frontend/package-lock.json` après le premier `npm install` réussi. La release doit être construite avec `npm ci` à partir du lock file validé avant le passage à une release stable.

## Règles de contribution

- Toute nouvelle route doit avoir une validation de rôle et d'agence côté serveur.
- Ajouter des tests pour les accès autorisés, les accès interdits et les erreurs métier.
- Toute modification de schéma doit passer par une migration Alembic réversible.
- Ne pas stocker de secret, donnée personnelle ou rapport client dans le dépôt.
- Les fichiers doivent rester privés et être servis après vérification des permissions.
- Ne pas introduire de données de démonstration en production.
- Mettre à jour la documentation et le changelog.
