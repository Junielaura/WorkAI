# ADR 0001 — Monolithe modulaire FastAPI + Next.js

- **Statut :** accepté
- **Date :** 2026-12-10

## Contexte

SmartWork AI est une plateforme SaaS multi-tenant dont la cible couvre six modules
(documents, génération, dashboards, rapports, assistant/copilot, tâches/workflows),
des capacités avancées et un module d'abonnement. Le porteur de projet démarre sur une
base neuve (`WorkAI`) sans équipe d'exploitation dédiée.

## Décision

Adopter un **monolithe modulaire** :

- `backend/` : FastAPI, SQLAlchemy 2, Alembic, Pydantic v2, Celery pour les traitements asynchrones.
- `frontend/` : Next.js 14 (App Router), React 18, TypeScript strict, Tailwind.
- Découpage backend par modules métier (`modules/<domain>/router|service|schemas|models`),
  avec des couches `core/` (config, sécurité, erreurs, permissions) et `db/` partagées.
- Déploiement via Docker Compose (PostgreSQL + pgvector, Redis, Ollama, backend, worker, frontend).

## Alternatives écartées

- **Microservices immédiats** : surcoût opérationnel et de coordination disproportionné à ce stade.
- **Reprise de `SmartWorkAI_MVP`** : écartée par décision D1 (greenfield), ce dépôt reste une référence fonctionnelle non déployée.
- **BaaS / framework full-stack unique** : moins de contrôle sur le RBAC, l'isolation tenant et la traçabilité.

## Conséquences

- Un seul déploiement à exploiter, migrations et tests centralisés.
- Les frontières de modules restent explicites pour permettre une extraction ultérieure.
- Les traitements longs (ingestion, OCR, génération) passent par Celery.
- Toute logique métier reste côté serveur ; le frontend ne fait qu'orchestrer l'API.
