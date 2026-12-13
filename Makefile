.PHONY: dev test lint migrate admin down logs

dev:
	cp -n .env.example .env || true
	docker compose up --build -d

test:
	cd backend && python -m pytest -q

lint:
	cd backend && ruff check app tests migrations
	cd frontend && npm run lint

migrate:
	docker compose exec backend alembic upgrade head

admin:
	@echo 'Usage: docker compose exec backend python -m scripts.create_admin --email admin@example.dz --name "Admin ProFix" --password "<12+ chars>"'

logs:
	docker compose logs -f --tail=150

down:
	docker compose down
