# Guide d'installation

## Prérequis

- Docker 24+ et Docker Compose v2, **ou** Python 3.11+ et Node.js 20+ pour un démarrage local.
- 4 Go de RAM minimum (8 Go recommandés avec Ollama).
- Les ports `3000`, `8000`, `5433` et `6380` doivent être libres.

## Démarrage recommandé (Docker)

```bash
cp .env.example .env
# Modifiez au minimum SECRET_KEY et les mots de passe PostgreSQL.
docker compose up -d --build
docker compose ps
```

Services exposés :

| Service | URL |
| --- | --- |
| Frontend | http://localhost:3000 |
| API / Swagger | http://localhost:8000/docs |
| Santé | http://localhost:8000/health |
| Métriques | http://localhost:8000/metrics |
| PostgreSQL | localhost:5433 |
| Redis | localhost:6380 |

Le conteneur backend applique automatiquement `alembic upgrade head` au démarrage.

Le service `beat` planifie l'exécution des rapports périodiques dus (balayage horaire via
`smartwork.reports.run_due`). Il doit tourner en **une seule instance** ; le fichier de planning
est persisté dans le volume `beat_data`.

### Activer Ollama (LLM local)

```bash
docker compose --profile ai up -d ollama
docker compose exec ollama ollama pull mistral
```

Sans Ollama, l'application reste utilisable : embeddings désactivés et réponses extractives.
Voir `LLM_PROVIDER`, `EMBEDDINGS_ENABLED` et `LLM_MODEL` dans `.env.example`.

## Développement local

### Backend

```bash
cd backend
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt -r requirements-dev.txt
cp ../.env.example ../.env   # si ce n'est pas déjà fait
.venv/bin/alembic upgrade head
.venv/bin/uvicorn app.main:app --reload --port 8000
```

Tests et qualité :

```bash
cd backend
.venv/bin/python -m pytest -q
.venv/bin/ruff check app tests
.venv/bin/mypy app
```

### Frontend

```bash
cd frontend
npm install
npm run dev
```

Contrôles :

```bash
npm run typecheck
npm run lint
npm test          # tests unitaires Vitest
npm run build
npm run test:e2e  # Playwright (nécessite npx playwright install chromium)
```

## Configuration

Les variables sont documentées dans `.env.example`. Les plus importantes :

- `DATABASE_URL` : connexion PostgreSQL (`postgresql+psycopg://…`).
- `SECRET_KEY` : clé de signature JWT, **obligatoirement longue et aléatoire** en production.
- `CORS_ORIGINS` : origines frontend autorisées, séparées par des virgules.
- `STORAGE_DIR` : répertoire des fichiers importés.
- `DOCUMENT_PROCESSING_MODE` : `inline` ou `celery`.
- `REDIS_URL` : broker Celery.
- `REPORT_*` : fenêtres de fraîcheur et historique des rapports.

## Initialisation des données

- Les offres **Free**, **Premium** et **Business** sont créées automatiquement à la première
  consultation de `/api/v1/plans/public`.
- Chaque inscription crée une organisation, un abonnement Free et un portefeuille de 100 crédits.
- Aucun compte administrateur global n'est pré-créé : le premier utilisateur inscrit est
  propriétaire de sa propre organisation. Les rôles s'appliquent à l'organisation.

## OCR et documents scannés

L'OCR utilise Tesseract via PyMuPDF. Pour les PDF scannés, installez Tesseract dans l'image ou
l'hôte (`apt-get install tesseract-ocr tesseract-ocr-fra`). Sans Tesseract, les PDF sans couche
texte sont marqués `failed` avec un message explicite.

## Dépannage

| Symptôme | Cause probable | Solution |
| --- | --- | --- |
| `pgvector` introuvable | Python système utilisé | Utilisez `backend/.venv/bin/python`. |
| Connexion DB refusée | Port 5433 vs 5432 | Utilisez `localhost:5433` hors Docker. |
| Métriques vides | Aucune requête depuis le démarrage | Normal : les compteurs sont en mémoire. |
| Réponses IA pauvres | Ollama absent | Lancez le profil `ai` ou acceptez le mode extractif. |
| Upload PDF refusé | Tesseract absent / fichier vide | Installez Tesseract ou fournissez un PDF texte. |

## Mise à jour

```bash
docker compose pull
docker compose up -d --build
docker compose run --rm backend alembic upgrade head
```

Sauvegardez avant toute migration : voir `docs/ADMIN_GUIDE.md` et `scripts/backup.sh`.
