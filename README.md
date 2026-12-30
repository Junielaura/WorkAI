# SmartWork AI

Plateforme SaaS d'intelligence documentaire : ingestion et classification de documents,
assistant IA sourcé, Copilot sous validation humaine, livrables, CV, dashboards vérifiables,
rapports périodiques, tâches, automatisations, facturation et capacités d'analyse — avec
isolation multi-tenant et permissions côté serveur.

## État général

- **Phases 6 et 7 terminées** : monétisation (paiement provider abstraction, changement d'offre,
  consommation de crédits) et industrialisation (CI sécurité, init script, lint/typecheck).
- Voir `docs/LIMITATIONS.md` pour les intégrations encore partielles ou volontairement locales.

## Fonctionnalités

- **Documents** : PDF/DOCX/XLSX/CSV, versions, OCR optionnel, classification déterministe,
  machine à états (validation, traitement, indexation, prêt, échec, annulation), recherche
  sourcée et réindexation.
- **Assistant** : RAG avec citations et abstention ; fournisseur Ollama ou mode extractif ;
  dictée navigateur.
- **Copilot** : missions multi-étapes avec approbation humaine.
- **Livrables et rapports** : génération déterministe, contrôles de fraîcheur/complétude,
  cycle de validation/publication, exports JSON/CSV/DOCX/PDF/XLSX.
- **CV** : éditeur multi-CV privé avec aperçu en direct, modèles, typographie (taille,
  interligne), autosauvegarde, import
  PDF/DOCX, parcours LinkedIn guidé, photo de profil et export PDF/DOCX.
- **Dashboards** : import de datasets, KPI persistés, filtres, comparaisons, graphiques SVG
  interactifs, exports.
- **Travail** : tâches Kanban avec commentaires, workflows validés/simulés/publiés/exécutés
  avec idempotence.
- **Monétisation** : offres publiques en base, abonnement Free automatique, quotas, crédits
  et historique de consommation. Change de plan via API, ajustement automatique des quotas
  et du solde de crédits. Le provider Mock simule le paiement en développement; Stripe Checkout
  et la confirmation par webhook sont disponibles avec `BILLING_PROVIDER=stripe` et la
  configuration des secrets/prix.
- **Capacités** : Knowledge Hub, prévisions et anomalies déterministes, sandbox statistique,
  Marketplace de workflows, connecteurs, centre d'activité.
- **Exploitation** : `/health`, `/metrics`, logs JSON, audit, scripts de sauvegarde/restauration,
  CI GitHub Actions.

## Stack

| Couche | Technologies |
|---|---|
| Backend | Python 3.11+, FastAPI, SQLAlchemy 2, Alembic, Pydantic v2, Celery |
| Ingestion | PyMuPDF (+ OCR Tesseract optionnel), python-docx, openpyxl, csv |
| Données | PostgreSQL 16 + pgvector, Redis |
| IA | Ollama optionnel derrière des abstractions embeddings/chat ; repli lexical et extractif |
| Frontend | Next.js 14 (App Router), React 18, TypeScript strict, Tailwind CSS |
| Tests | pytest, Vitest, Playwright |
| Infra | Docker Compose (db, redis, ollama `profile ai`, backend, worker, beat, frontend) |

## Démarrage rapide

```bash
cp .env.example .env
make up
```

- Frontend : http://localhost:3000
- API / Swagger : http://localhost:8000/docs
- Santé : http://localhost:8000/health · Métriques : http://localhost:8000/metrics
- PostgreSQL : `localhost:5433` · Redis : `localhost:6380`

Migrations appliquées automatiquement par le service backend. Le service `beat` planifie
l'exécution des rapports dus (balayage horaire) : gardez-le à **une seule instance**. Profil IA
local optionnel :

```bash
docker compose --profile ai up -d ollama
docker compose exec ollama ollama pull mistral
```

## Développement

### Backend

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt
make migrate
uvicorn app.main:app --reload
```

```bash
.venv/bin/python -m pytest -q     # 125 tests
.venv/bin/ruff check app tests
.venv/bin/mypy app
```

### Frontend

```bash
cd frontend
npm install
npm run dev
```

```bash
npm run typecheck
npm run lint
npm test              # 4 tests unitaires Vitest
npm run build
npm run test:e2e      # 11 scénarios Playwright (port 3100)
```

## Scripts utiles

- `scripts/init.sh` : migrations, semis de plans par défaut, exécution rapide des tests
- `scripts/restore.sh` : restauration complète depuis une sauvegarde
- `make backend-test` : exécute les tests backend
- `make backend-lint` : lint et typage backend
- `make frontend-lint` : lint frontend
- `make frontend-build` : build frontend

## Documentation

| Document | Contenu |
|---|---|
| [Installation](docs/INSTALLATION.md) | Prérequis, Docker, local, OCR, dépannage. |
| [Guide utilisateur](docs/USER_GUIDE.md) | Parcours fonctionnel complet. |
| [Guide administrateur](docs/ADMIN_GUIDE.md) | Rôles, offres, connecteurs, sauvegardes, supervision. |
| [API](docs/API.md) | Authentification, conventions, endpoints, exemples. |
| [Architecture](docs/ARCHITECTURE.md) | Composants, multi-tenant, RAG, sécurité. |
| [Séquences](docs/SEQUENCES.md) | Inscription, ingestion, assistant, rapports, workflows. |
| [Modèle de données](docs/DATA_MODEL.md) | ER, tables, tenacity, migrations. |
| [Déploiement](docs/DEPLOYMENT.md) | Production, TLS, scaling, rollback, checklist. |
| [Limites](docs/LIMITATIONS.md) | Écarts et intégrations partielles assumés. |
| [Audit initial](docs/audit-phase0.md) | Audit et plan par lots. |

## Configuration

Variables principales (détail dans `.env.example`) :

- `SECRET_KEY`, `DATABASE_URL`, `REDIS_URL`, `CORS_ORIGINS`.
- `LLM_PROVIDER`, `LLM_MODEL`, `OLLAMA_HOST`, `EMBEDDINGS_ENABLED`.
- `RAG_TOP_K`, `RAG_MIN_RESULTS`, `ABSTAIN_MESSAGE`.
- `STORAGE_DIR`, `MAX_UPLOAD_SIZE_MB`, `DOCUMENT_PROCESSING_MODE`.
- `CHUNK_MAX_CHARS`, `CHUNK_OVERLAP_CHARS`.
- `NEXT_PUBLIC_API_URL`.
- `BILLING_PROVIDER` : définit le provider de paiement (`mock` par défaut).

## Rôles et permissions

`owner`, `admin`, `collaborator`, `validator`, `reader`. La matrice source se trouve dans
`backend/app/core/permissions.py` ; toutes les routes sensibles sont contrôlées côté serveur.

## Sauvegarde

```bash
./scripts/backup.sh
./scripts/restore.sh backups/<timestamp>
```

## Règles du projet

- Aucune donnée fictive ni démo trompeuse dans l'interface.
- Aucun prix ni quota codé en dur côté frontend : la tarification vient de l'API.
- Toute route sensible dépend d'une permission serveur.
- L'IA n'invente pas : réponses sourcées, abstention explicite, livrables validés par un humain.
- Les valeurs numériques de référence proviennent de calculs déterministes, jamais du LLM.
- Aucun secret dans le dépôt.# WorkAI
