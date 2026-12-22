# Architecture

## Vue système

```mermaid
flowchart LR
    U[Utilisateur] -->|HTTPS| F[Frontend Next.js 14]
    F -->|REST JSON| A[API FastAPI]
    A --> D[(PostgreSQL + pgvector)]
    A --> R[(Redis)]
    A --> S[Stockage fichiers local]
    R --> W[Worker Celery]
    W --> D
    W --> S
    A -. optionnel .-> O[Ollama / fournisseur LLM]
    A --> P[Prometheus /metrics]
```

## Composants

- **Frontend** : App Router, composants clients pour les interactions, rendu statique des pages
  publiques. Aucune donnée métier n'est codée en dur : les écrans appellent l'API.
- **API** : FastAPI, modules métier indépendants, validation Pydantic, permissions par rôle.
- **PostgreSQL** : source de vérité relationnelle ; `pgvector` pour les embeddings.
- **Redis/Celery** : traitement asynchrone des documents et tâches planifiées des rapports.
- **Stockage** : fichiers originaux et exports temporaires ; abstraction dans
  `app/services/storage.py`.
- **Ollama** : fournisseur LLM optionnel. Sans lui, le mode extractif reste actif.

## Organisation du backend

```text
backend/app/
  api/v1/router.py        agrégation des routeurs
  core/                   config, sécurité, permissions, erreurs, métriques
  db/                     Base, session, imports agrégés des modèles
  modules/
    auth users organizations
    documents collections
    assistant copilot
    deliverables
    dashboards reports notifications
    tasks workflows
    billing capabilities
  services/               extraction, embeddings, LLM, stockage, classification
  workers/                Celery
```

Chaque module suit le même contrat : `models.py`, `schemas.py`, `service.py`, `router.py`.
La logique métier reste dans `service.py` ; les routeurs orchestrent validation, permissions et
audit.

## Multi-tenant

- Chaque ressource métier porte `organization_id`.
- `get_org_context` résout l'organisation active via l'appartenance et l'en-tête
  `X-Organization-Id`.
- Les services comparent systématiquement `organization_id` avant lecture ou mutation.
- Les contraintes d'unicité sont généralement portées par `(organization_id, …)`.

## Sécurité

```mermaid
flowchart TD
    J[JWT access token] --> C[get_current_user]
    H[X-Organization-Id] --> M[Membership lookup]
    C --> M
    M --> R[Role]
    R --> P[require_permission]
    P --> E[Endpoint]
    E --> A[Audit log]
```

- Mots de passe hachés avec Argon2 (`pwdlib`).
- Refresh tokens stockés hachés et révocables.
- Aucun secret n'est renvoyé par l'API.
- Les erreurs applicatives exposent un code stable sans fuite interne.
- CORS restreint par configuration.

## Traitement des documents

1. Upload validé (taille, extension, type MIME, checksum).
2. Écriture du fichier dans `STORAGE_DIR`.
3. Extraction texte (PDF/DOCX/XLSX/CSV), OCR optionnel pour PDF scannés.
4. Classification déterministe + confiance.
5. Chunking et embeddings (si activés).
6. Indexation et statut `ready`.

En mode `celery`, l'API enfile la tâche ; en mode `inline`, le traitement est synchrone.

## RAG et LLM

- Les chunks pertinents sont sélectionnés par similarité vectorielle ou recherche textuelle de
  repli.
- Le contexte est envoyé au fournisseur configuré (`extractive`, `ollama`, `openai`).
- Les réponses exposent les sources et le fournisseur utilisé.
- Les abstentions sont explicites lorsque le contexte est insuffisant.

## Observabilité

- Logs JSON avec identifiant de requête.
- `X-Request-ID` renvoyé sur chaque réponse.
- `/health` et `/metrics`.
- Journal d'audit persistant consultable dans l'application.

## Décisions structurantes

| Décision | Raison |
| --- | --- |
| FastAPI + SQLAlchemy 2 | Typage, validation, migrations explicites. |
| Modules verticaux | Frontières lisibles, tests ciblés, évolution par lot. |
| Permissions en base de rôles | Contrôle serveur simple et vérifiable. |
| Stockage local abstrait | Remplaçable par S3 sans changer les services métier. |
| Calculs déterministes | Reproductibilité des rapports, KPI et prévisions. |
| OCR optionnel | Le cœur fonctionne sans dépendance système lourde. |
