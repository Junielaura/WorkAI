# Diagrammes de séquence

## Inscription et attribution de l'offre

```mermaid
sequenceDiagram
    actor U as Utilisateur
    participant F as Frontend
    participant A as API Auth
    participant B as Billing
    participant DB as PostgreSQL

    U->>F: Formulaire d'inscription
    F->>A: POST /auth/register
    A->>DB: Créer User
    A->>DB: Créer Organization + Membership owner
    A->>B: assign_plan(free)
    B->>DB: Créer Subscription + CreditWallet
    A->>DB: Créer RefreshToken
    A-->>F: access_token + refresh_token
    F-->>U: Redirection dashboard
```

## Import et indexation d'un document

```mermaid
sequenceDiagram
    actor U as Utilisateur
    participant F as Frontend
    participant A as API Documents
    participant S as Stockage
    participant X as Extraction/OCR
    participant DB as PostgreSQL
    participant Q as Celery

    U->>F: Sélectionne un fichier
    F->>A: POST /documents (multipart)
    A->>S: Écrit le fichier
    A->>DB: Document + Version (received)
    alt mode celery
        A->>Q: process_document.delay
        A-->>F: 201 processing
    else mode inline
        A->>X: Extraire le texte
        X-->>A: Blocs + provenance
        A->>A: Classifier
        A->>DB: Chunks + embeddings
        A-->>F: 201 ready
    end
```

## Question à l'assistant

```mermaid
sequenceDiagram
    actor U as Utilisateur
    participant A as API Assistant
    participant DB as PostgreSQL
    participant L as LLM / mode extractif

    U->>A: POST /conversations/{id}/messages
    A->>DB: Charger la conversation
    A->>DB: Rechercher les chunks pertinents
    A->>L: Contexte + question
    L-->>A: Réponse + citations
    A->>DB: Sauver message, sources, usage
    A-->>U: Réponse structurée
```

## Génération et publication d'un rapport

```mermaid
sequenceDiagram
    actor U as Utilisateur
    participant A as API Rapports
    participant D as Documents/Dashboards
    participant DB as PostgreSQL

    U->>A: POST /reports/{id}/run
    A->>D: Vérifier sources, fraîcheur, KPI
    D-->>A: Contenu + alertes
    A->>DB: ReportRun (generated)
    U->>A: POST .../runs/{run}/approve
    A->>DB: Statut approved
    U->>A: POST .../runs/{run}/publish
    A->>DB: Statut published
    U->>A: GET .../export?format=pdf
    A-->>U: Fichier PDF
```

## Exécution d'un workflow

```mermaid
sequenceDiagram
    actor U as Utilisateur
    participant A as API Workflows
    participant S as Service Workflows
    participant T as Tâches
    participant N as Notifications
    participant DB as PostgreSQL

    U->>A: POST /workflows/{id}/run (idempotency_key)
    A->>DB: Chercher une exécution avec la même clé
    alt clé déjà utilisée
        DB-->>A: Run existant
        A-->>U: Run existant
    else nouvelle exécution
        A->>S: Exécuter les étapes
        S->>T: Créer les tâches
        S->>N: Créer les notifications
        S->>DB: WorkflowRun succeeded/failed
        A-->>U: Résultat
    end
```
