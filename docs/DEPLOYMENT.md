# Déploiement

## Topologie recommandée

```mermaid
flowchart TB
    Internet --> Proxy[Reverse proxy TLS<br/>Nginx / Traefik / Caddy]
    Proxy --> FE[Frontend Next.js]
    Proxy --> API[API FastAPI]
    API --> PG[(PostgreSQL 16 + pgvector)]
    API --> Redis[(Redis)]
    Redis --> Worker[Celery Worker]
    Worker --> PG
    API --> Vol[(Volume stockage)]
    Worker --> Vol
    Proxy --> Metrics[Scrape /metrics]
```

## Variables de production

Copiez `.env.example` et renseignez au minimum :

```dotenv
ENVIRONMENT=production
SECRET_KEY=<secret aléatoire de 64+ caractères>
POSTGRES_PASSWORD=<mot de passe fort>
DATABASE_URL=postgresql+psycopg://user:password@db:5432/smartwork
REDIS_URL=redis://redis:6379/0
CORS_ORIGINS=https://app.example.com
STORAGE_DIR=/data/storage
DOCUMENT_PROCESSING_MODE=celery
EMBEDDINGS_ENABLED=true
```

Ne versionnez jamais le fichier `.env`.

## Déploiement Docker Compose

```bash
docker compose build
docker compose up -d
docker compose run --rm backend alembic upgrade head
docker compose ps
curl -fsS https://app.example.com/health
```

Le worker doit tourner en permanence pour les documents asynchrones et les rapports planifiés.

## Reverse proxy et TLS

- Terminez TLS au proxy et redirigez HTTP vers HTTPS.
- Transmettez `X-Forwarded-For` et `X-Forwarded-Proto`.
- Limitez la taille des uploads au niveau du proxy et de l'API.
- Ajoutez les en-têtes de sécurité usuels (HSTS, `X-Content-Type-Options`, frame deny).

## Migrations et rollback

```bash
docker compose run --rm backend alembic current
docker compose run --rm backend alembic upgrade head
docker compose run --rm backend alembic downgrade -1   # rollback ponctuel
```

Avant toute migration : `./scripts/backup.sh`. Un downgrade ne restaure pas les fichiers déjà
supprimés ; privilégiez la restauration complète en cas d'incident majeur.

## Sauvegarde

```bash
./scripts/backup.sh
```

Contenu : dump PostgreSQL + copie du volume de stockage. Planifiez une tâche cron quotidienne,
testez mensuellement la restauration et conservez les sauvegardes hors du serveur.

## Supervision

- Sonde : `GET /health`.
- Métriques : `GET /metrics` (Prometheus).
- Logs JSON sur stdout.
- Surveillez : taux d'erreur 5xx, latence API, files Celery, échecs de rapports, espace disque.

Les métriques HTTP sont en mémoire par processus ; agrégez-les avec Prometheus et un exporter
adapté si vous scalez horizontalement.

## Scaling

- API et frontend sont sans état : répliquez derrière le proxy.
- Les workers Celery peuvent être répliqués ; Redis sert de broker.
- PostgreSQL : réplique en lecture si nécessaire, sauvegardes testées.
- Stockage local : pour plusieurs réplicas, remplacez l'implémentation par un stockage objet
  partagé (S3) ou un volume réseau.

## Checklist de mise en production

- [ ] `SECRET_KEY` et mots de passe changés.
- [ ] `CORS_ORIGINS` restreint au domaine réel.
- [ ] TLS actif et redirection HTTP → HTTPS.
- [ ] Migrations appliquées et `alembic current` vérifié.
- [ ] Worker Celery démarré.
- [ ] Sauvegarde initiale réalisée et restauration testée.
- [ ] `/health` et `/metrics` supervisés.
- [ ] Taille d'upload et timeouts du proxy alignés.
- [ ] Ollama ou fournisseur LLM configuré (ou mode extractif assumé).
