.PHONY: help up down logs backend-test backend-lint frontend-install frontend-build frontend-lint migrate

help:
	@echo "Targets: up down logs migrate backend-test backend-lint frontend-install frontend-build frontend-lint"

up:
	docker compose up -d --build

down:
	docker compose down

logs:
	docker compose logs -f --tail=100

migrate:
	docker compose run --rm backend alembic upgrade head

backend-test:
	cd backend && pytest -q

backend-lint:
	cd backend && ruff check app tests && mypy app

frontend-install:
	cd frontend && npm install

frontend-build:
	cd frontend && npm run build

frontend-lint:
	cd frontend && npm run lint
