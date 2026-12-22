# Modèle de données

## Vue relationnelle

```mermaid
erDiagram
    ORGANIZATIONS ||--o{ MEMBERSHIPS : has
    USERS ||--o{ MEMBERSHIPS : joins
    ORGANIZATIONS ||--o{ DOCUMENTS : owns
    DOCUMENTS ||--o{ DOCUMENT_VERSIONS : versions
    DOCUMENT_VERSIONS ||--o{ DOCUMENT_CHUNKS : chunks
    ORGANIZATIONS ||--o{ COLLECTIONS : owns
    COLLECTIONS ||--o{ DOCUMENTS : groups
    ORGANIZATIONS ||--o{ CONVERSATIONS : owns
    CONVERSATIONS ||--o{ MESSAGES : contains
    MESSAGES ||--o{ MESSAGE_SOURCES : cites
    ORGANIZATIONS ||--o{ MISSIONS : owns
    MISSIONS ||--o{ MISSION_STEPS : contains
    ORGANIZATIONS ||--o{ DELIVERABLES : owns
    DELIVERABLES ||--o{ DELIVERABLE_VERSIONS : versions
    DELIVERABLE_VERSIONS ||--o{ DELIVERABLE_SOURCES : cites
    ORGANIZATIONS ||--o{ DASHBOARDS : owns
    DASHBOARDS ||--o{ DASHBOARD_DATASETS : contains
    DASHBOARDS ||--o{ DASHBOARD_KPIS : contains
    ORGANIZATIONS ||--o{ REPORTS : owns
    REPORTS ||--o{ REPORT_RUNS : executes
    ORGANIZATIONS ||--o{ NOTIFICATIONS : receives
    ORGANIZATIONS ||--o{ TASKS : owns
    TASKS ||--o{ TASK_COMMENTS : has
    ORGANIZATIONS ||--o{ WORKFLOWS : owns
    WORKFLOWS ||--o{ WORKFLOW_RUNS : executes
    ORGANIZATIONS ||--o{ PLANS : subscribes
    PLANS ||--o{ PLAN_FEATURES : defines
    PLANS ||--o{ SUBSCRIPTIONS : selected
    ORGANIZATIONS ||--|| SUBSCRIPTIONS : has
    ORGANIZATIONS ||--|| CREDIT_WALLETS : owns
    CREDIT_WALLETS ||--o{ CREDIT_TRANSACTIONS : records
    ORGANIZATIONS ||--o{ KNOWLEDGE_ARTICLES : owns
    ORGANIZATIONS ||--o{ CONNECTORS : owns
    ORGANIZATIONS ||--o{ AUDIT_LOGS : logs
```

## Tables principales

### Identité et organisation

- `users` : compte global (e-mail unique, hash Argon2, actif).
- `organizations` : espace de travail, slug unique, statut.
- `memberships` : lien utilisateur/organisation + rôle ; unique par paire.
- `refresh_tokens` : hash du token, expiration, révocation.

### Documents

- `collections` : dossiers d'organisation.
- `documents` : métadonnées, statut, type classifié, confiance, fichier courant.
- `document_versions` : versions successives, statut, checksum, stockage.
- `document_chunks` : extraits indexés, page/feuille/localisation, embedding optionnel.

### Intelligence

- `conversations`, `messages`, `message_sources` : historique et citations.
- `ai_usage_events` : consommation par appel.
- `missions`, `mission_steps` : missions Copilot.
- `deliverables`, `deliverable_versions`, `deliverable_sources` : livrables et traçabilité.

### Analyse et reporting

- `dashboards`, `dashboard_datasets`, `dashboard_kpis` : configurations et snapshots.
- `reports`, `report_runs` : définition, exécutions, contenu, checks, cycle de vie.
- `notifications` : messages utilisateur liés aux événements.

### Travail et automatisation

- `tasks`, `task_comments` : Kanban, assignation, discussion.
- `workflows`, `workflow_runs` : définition versionnée, exécutions idempotentes.

### Monétisation

- `plans`, `plan_features` : offres publiques et limites.
- `subscriptions` : une souscription active par organisation.
- `credit_wallets`, `credit_transactions` : solde et historique des crédits.

### Capacités et audit

- `knowledge_articles` : base de connaissances, tags, statut.
- `connectors` : configuration d'intégration (sans exécution sortante).
- `audit_logs` : action, ressource, acteur, résultat, métadonnées.

## Règles de tenancy

- Les tables métier portent `organization_id` et filtrent systématiquement dessus.
- Les suppressions en cascade partent de `organizations` ou du parent métier.
- Les assignations (`assignee_id`) sont validées contre `memberships`.
- Les identifiants sont des UUID générés côté application.

## Migrations

Les migrations Alembic vont de `0001` à `0011` :

1. socle auth/organisations,
2. documents,
3. assistant/copilot,
4. livrables,
5. dashboards,
6. rapports,
7. intelligence documentaire,
8. offres/abonnements,
9. tâches/workflows,
10. crédits/consommation,
11. knowledge/connecteurs.

Toujours exécuter `alembic upgrade head` après déploiement et sauvegarder avant migration.
