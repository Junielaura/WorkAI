# SMARTWORK AI
# DOCUMENT DE CONCEPTION — VERSION FINALE ENRICHIE

**Version du document :** 1.1 — Révision et correction  
**Référence :** Cahier des charges SmartWork AI — Application finale, version 3.0 — Cible finale enrichie  
**Date de révision :** 4 décembre 2026  
**Statut :** Document de conception révisé — à valider avant contractualisation technique

---

## Historique des versions

| Version | Date | Description |
|---|---|---|
| 1.0 | 27 novembre 2026 | Version initiale du document de conception |
| 1.1 | 4 décembre 2026 | Corrections rédactionnelles, harmonisation UML et architecture, suppression des doublons, clarification des états et des choix techniques |

## Sommaire

1. Objet du document et statut
2. Vision, objectifs et périmètre
3. Acteurs, rôles et responsabilités
4. Architecture fonctionnelle
5. Architecture logique et composants
6. Diagramme UML de cas d’utilisation
7. Diagrammes UML de séquence
8. Diagrammes UML d’activité
9. Diagrammes UML d’états-transitions
10. Modèle de données et diagrammes de classes
11. Règles métier et gouvernance de l’IA
12. Sécurité, confidentialité et séparation public/privé
13. Déploiement, exploitation et résilience
14. Interfaces et API
15. Exigences non fonctionnelles et critères de recette
16. Feuille de route et décisions à confirmer
17. Glossaire

---

# 1. Objet du document et statut

Le présent document décrit la conception fonctionnelle, logique, technique et opérationnelle de **SmartWork AI** dans sa cible finale enrichie. Il transforme le cahier des charges final en vues de conception destinées aux équipes produit, métier, développement, assurance qualité et exploitation.

Le cahier des charges demeure la référence normative. Ce document précise les interactions, les composants, les modèles de données, les états et les scénarios UML. Il ne signifie pas que toutes les fonctionnalités sont déjà développées ou déployées.

Les choix non arrêtés — moteur vectoriel, fournisseur LLM, limites de fichiers, politique de conservation, hébergement de production et fournisseurs des connecteurs — sont explicitement conservés comme décisions à confirmer.

# 2. Vision, objectifs et périmètre

## 2.1 Vision

SmartWork AI est une plateforme intelligente de productivité et d’aide à la décision. Elle permet de centraliser des documents et des données, de les comprendre et de les interroger en langage naturel, de produire des analyses et des livrables professionnels, d’automatiser des processus et de faciliter la collaboration.

La solution comporte deux surfaces distinctes :

- **Expérience publique :** site de découverte, sandbox, mini-outils, ressources, feedback et communauté. Les démonstrations s’appuient sur des données synthétiques ou explicitement autorisées.
- **Espaces de travail privés :** environnements multi-organisations protégés par authentification, rôles, permissions et isolation des données.

La séparation technique entre les espaces publics, les environnements de démonstration et les espaces privés est obligatoire.

## 2.2 Objectifs

- Centraliser documents, analyses, tâches, rapports et résultats de traitement.
- Automatiser l’extraction, la classification, l’indexation, la recherche, la synthèse et la génération.
- Produire des livrables DOCX, PDF, XLSX et PPTX.
- Créer des tableaux de bord et des indicateurs clés vérifiables.
- Programmer des rapports périodiques avec contrôle de fraîcheur, de complétude et validation.
- Coordonner des missions multi-étapes par des agents spécialisés.
- Concevoir, simuler, versionner, publier et surveiller des workflows.
- Fournir des analyses prédictives explicables et des alertes qui ne sont pas présentées comme des certitudes.
- Mettre à disposition Knowledge Hub, marketplace, partage public contrôlé, collaboration, Activity Center, Voice et Connect.

## 2.3 Périmètre fonctionnel final

| Module | Fonctions principales | Résultats et contrôles |
|---|---|---|
| 1 — Importation et compréhension documentaire | Import PDF natif/scanné, DOCX, XLSX, CSV ; validation ; extraction, OCR, classification, segmentation, indexation et gestion des versions. | Original conservé ; passages liés à leur source ; pages/feuilles référencées ; aperçu et correction de classification. |
| 2 — Génération de livrables | Génération DOCX, PDF, XLSX et PPTX à partir de modèles et de consignes ; aperçu, édition et régénération. | Sources, version du modèle, paramètres et auteur tracés ; données numériques provenant du moteur de calcul. |
| 3 — Dashboards et visuels | Profilage tabulaire, définition des KPI, calcul Pandas/SQL, graphiques, filtres, comparaisons et exports. | Chaque KPI possède une définition, une formule, une unité, une période et une provenance. |
| 4 — Rapports périodiques | Fréquence, fuseau horaire, période, sources, collecte, contrôle de fraîcheur, comparaison, génération et validation. | Brouillon, validation, publication ou rejet ; historique et relances contrôlées. |
| 5 — Assistant conversationnel | Questions sur corpus autorisé, synthèses, comparaisons, explication de KPI, demandes de livrables et missions multi-étapes. | Réponses sourcées ; abstention si information absente ou ambiguë ; droits vérifiés avant recherche. |
| 6 — Tâches, workflows et suivi | Affectation, échéances, commentaires, notifications, statuts, déclencheurs, automatisations et audit. | Responsable, statut et historique pour chaque tâche ; actions sensibles journalisées. |
| Capacités enrichies | Copilot multi-agents, Automation Studio, Predict, expérience publique, Knowledge Hub, marketplace, rapports partageables, collaboration, Activity Center, Voice et Connect. | Permissions minimales, approbations, quotas, versionnement, modération, révocation et traçabilité. |

## 2.4 Principes de conception

1. **Humain dans la boucle :** les actions sensibles, publications et diffusions externes nécessitent une confirmation explicite.
2. **Traçabilité :** les missions, exécutions, sources, versions, validations et erreurs sont historisées.
3. **Moindre privilège :** chaque agent et connecteur reçoit uniquement les droits indispensables.
4. **Résultats explicables :** sources, hypothèses, limites et incertitudes sont présentées lorsque pertinentes.
5. **Robustesse :** timeouts, reprises limitées, idempotence, quotas et contrôle des coûts.
6. **Architecture modulaire :** responsabilités séparées, sans imposer un déploiement en microservices dès le départ.
7. **Calcul déterministe :** les calculs et KPI sont exécutés par des fonctions testées, et non inventés par un LLM.

Le système ne remplace pas la validation métier. Les prédictions sont des estimations et les recommandations restent soumises au contrôle humain.

# 3. Acteurs, rôles et responsabilités

| Acteur | Responsabilités | Droits et limites |
|---|---|---|
| Administrateur | Gérer comptes, organisations, espaces, paramètres, rôles, modèles, connecteurs et journaux. | Administration dans le périmètre autorisé ; accès audité. |
| Collaborateur | Importer des documents, lancer des analyses et missions, interroger l’assistant, préparer des livrables et workflows. | Accès limité aux espaces et outils autorisés ; actions sensibles soumises à approbation. |
| Validateur / Responsable | Contrôler les données et rapports, commenter, approuver ou rejeter, autoriser certaines diffusions. | Peut valider uniquement dans son périmètre ; chaque décision est historisée. |
| Lecteur | Consulter documents, dashboards, rapports et tâches explicitement autorisés. | Lecture seule ; aucun accès implicite aux ressources non partagées. |
| Visiteur public | Découvrir le produit, exécuter les démonstrations et mini-outils publics. | Données fictives ou autorisées, quotas et environnement isolé ; aucun accès aux espaces privés. |
| Service externe | Fournir ou recevoir des données via un connecteur. | OAuth ou secrets protégés, scopes minimaux, consentement, quotas et révocation. |
| Agents IA | Exécuter des sous-tâches bornées dans une mission. | Composants logiciels, non-utilisateurs ; permissions héritées et limitées au contexte autorisé. |

Les contrôles d’accès combinent RBAC (rôles) et ABAC (attributs et contexte d’organisation/espace). Ils sont appliqués côté serveur à chaque recherche, appel d’agent, connecteur, export, partage et exécution de workflow.

# 4. Architecture fonctionnelle

Les formats initiaux prévus pour le traitement documentaire sont PDF natif, PDF scanné, DOCX, XLSX et CSV. Le traitement direct des images peut être ajouté dans une phase ultérieure. Les langues, tailles maximales et politiques de conservation sont configurables par organisation et doivent être arbitrées.

## 4.1 Vue fonctionnelle

```mermaid
flowchart TB
    V[Visiteur public] --> PUB[Expérience publique]
    U[Utilisateur authentifié] --> WS[Espace de travail privé]
    A[Administrateur] --> ADM[Administration et gouvernance]
    PUB --> TOOLS[Sandbox et mini-outils publics]
    WS --> DOC[Documents et recherche RAG]
    WS --> COP[Assistant et Copilot]
    WS --> GEN[Génération de livrables]
    WS --> DASH[Dashboards et KPI]
    WS --> REP[Rapports périodiques]
    WS --> TASK[Tâches et workflows]
    WS --> HUB[Knowledge Hub et marketplace]
    WS --> COL[Collaboration et Activity Center]
    WS --> VOICE[SmartWork Voice]
    WS --> CONN[SmartWork Connect]
    COP --> AG[Agents spécialisés]
    AG --> DOC
    AG --> DASH
    AG --> GEN
    TASK --> AUTO[Automation Studio]
    DASH --> PRED[SmartWork Predict]
    REP --> APPROVE[Validation humaine]
    GEN --> APPROVE
    APPROVE --> SHARE[Publication / partage contrôlé]
```

## 4.2 Description des domaines

- **Public Experience :** vitrine, sandbox, outils publics, ressources, feedback et découverte de la marketplace.
- **Workspace :** documents, conversations, tâches, rapports, dashboards, Knowledge Hub et collaboration.
- **Copilot :** comprend la demande, propose un plan, sélectionne des agents et outils, supervise les étapes et assemble les résultats.
- **Automation Studio :** éditeur visuel de déclencheurs, conditions et actions ; simulation, versionnement et exécution.
- **Predict :** calcul de tendances, détection d’anomalies et émission d’alertes explicables.
- **Connect :** adaptateurs externes, OAuth, API, synchronisation et gestion des permissions.
- **Activity Center :** flux unifié d’événements et notifications.

# 5. Architecture logique et composants

## 5.1 Architecture cible

Le système est conçu initialement comme un **monolithe modulaire**, avec des frontières fonctionnelles claires. Les composants pourront être séparés ultérieurement si les volumes, la disponibilité ou les besoins d’équipes le justifient.

```mermaid
flowchart TB
    subgraph CLIENTS["Couche présentation"]
      WEB[Next.js / React / Tailwind]
      PUBLIC[Portail public et sandbox]
    end
    subgraph APP["Couche applicative privée"]
      API[FastAPI — API REST]
      AUTH[Authentification / RBAC / ABAC / tenant]
      ORCH[Mission Orchestrator]
      REG[Agent & Tool Registry]
      DOC[Ingestion documentaire]
      RAG[Recherche RAG]
      GEN[Génération de livrables]
      DATA[Analytics / Dashboards]
      REP[Reporting]
      PRED[Predict]
      WF[Workflow Engine]
      CONN[Connectors Layer]
      ACT[Activity / Notifications]
    end
    subgraph ASYNC["Traitements asynchrones"]
      BEAT[Celery Beat]
      WORK[Celery Workers]
      REDIS[(Redis — broker / cache)]
    end
    subgraph STORE["Couche données"]
      PG[(PostgreSQL)]
      VEC[(pgvector ou moteur vectoriel retenu)]
      OBJ[(Stockage objet)]
    end
    subgraph EXT["Services externes"]
      LLM[Ollama ou fournisseur LLM compatible]
      OAUTH[Services OAuth / ERP / CRM / SQL]
      SPEECH[Services STT / TTS]
    end
    WEB --> API
    PUBLIC --> API
    API --> AUTH
    API --> ORCH
    ORCH --> REG
    ORCH --> DOC
    ORCH --> RAG
    ORCH --> GEN
    ORCH --> DATA
    ORCH --> REP
    ORCH --> WF
    API --> PRED
    API --> CONN
    API --> ACT
    DOC --> WORK
    REP --> BEAT
    WF --> BEAT
    BEAT --> REDIS
    WORK --> REDIS
    WORK --> PG
    WORK --> VEC
    WORK --> OBJ
    API --> PG
    API --> OBJ
    RAG --> VEC
    RAG --> LLM
    GEN --> LLM
    ORCH --> LLM
    CONN --> OAUTH
    WEB --> SPEECH
```

## 5.2 Couches et responsabilités

| Couche / service | Responsabilité | Technologies envisagées |
|---|---|---|
| Public Experience | Site vitrine, sandbox, mini-outils, ressources et feedback. | Next.js ; données synthétiques isolées. |
| Workspace Frontend | Modules métier, Copilot, dashboards, éditeurs de workflow, collaboration et Activity Center. | Next.js, React, Tailwind CSS. |
| API / Backend | Authentification, autorisation, contexte tenant, quotas, validation, versionnement et audit. | Python, FastAPI. |
| Mission Orchestrator | Planification des missions, dépendances, agents, approbations, budgets, annulation et reprise. | Service logique applicatif. |
| Agent / Tool Registry | Définition des agents et outils, schémas, scopes, versions et politiques. | Registre applicatif. |
| Workflow Engine | Déclencheurs, conditions, simulation, versionnement et exécution idempotente. | Celery, Redis, Celery Beat ; n8n éventuellement pour certains connecteurs. |
| Pipeline documentaire | Parsing, OCR, extraction, structuration, segmentation et indexation. | PyMuPDF, python-docx, Pandas, openpyxl, Tesseract OCR. |
| IA / RAG | Embeddings, recherche autorisée, synthèse et génération. | Ollama ou fournisseur compatible ; modèle d’embedding à confirmer ; pgvector ou ChromaDB à arbitrer. |
| Analytics / Predict | Calcul déterministe, anomalies, séries temporelles et explications. | Pandas, SQL, Plotly. |
| Connectors Layer | Adaptateurs externes, OAuth/secrets, synchronisation, quotas et audit. | Connecteurs cloud, email, SQL, ERP/CRM. |
| Data & Storage | Données relationnelles, index vectoriel, fichiers, exports et cache. | PostgreSQL, stockage objet compatible S3, Redis. |
| Event / Notification | Événements, Activity Center et notifications. | Service applicatif et tâches asynchrones. |
| Observability | Logs, métriques, traces, coûts IA et alertes. | Outil à sélectionner. |

**Clarification technologique :** pgvector et ChromaDB sont des options alternatives pour l’index vectoriel ; ils ne sont pas considérés comme deux stockages obligatoires. Redis est utilisé comme broker/cache si Celery est retenu. n8n est une intégration optionnelle et ne remplace pas le moteur métier de workflows sans décision explicite.

## 5.3 Flux d’une mission Copilot

1. L’utilisateur soumet une demande et sélectionne les ressources auxquelles il a accès.
2. L’API vérifie l’identité, le rôle, le tenant, les permissions et les quotas.
3. L’orchestrateur crée la mission et prépare un plan d’étapes.
4. Le plan est présenté à l’utilisateur avant exécution lorsque le scénario le requiert.
5. Les agents exécutent des sous-tâches avec un contexte limité.
6. Les résultats sont contrôlés, sourcés et agrégés.
7. Toute action sensible est suspendue jusqu’à approbation explicite.
8. Le livrable est présenté, puis validé, corrigé, exporté ou annulé.
9. Les événements et décisions sont inscrits dans l’Activity Center et l’audit.

# 6. Diagramme UML de cas d’utilisation

Le diagramme présente les services accessibles aux acteurs humains. Les agents IA et services externes sont des composants secondaires, pas des utilisateurs humains. Les liens entre acteurs et cas d’utilisation indiquent une participation fonctionnelle ; ils ne confèrent pas automatiquement tous les droits.

```mermaid
flowchart LR
  VIS[Visiteur public]
  COL[Collaborateur]
  VAL[Validateur / Responsable]
  LEC[Lecteur]
  ADM[Administrateur]
  EXT[Service externe]

  subgraph SW["Système SmartWork AI"]
    UC1((Découvrir la plateforme))
    UC2((Tester les outils publics))
    UC3((Importer et comprendre des documents))
    UC4((Interroger le corpus autorisé))
    UC5((Générer des livrables))
    UC6((Créer dashboards et KPI))
    UC7((Programmer et consulter les rapports))
    UC8((Gérer tâches et workflows))
    UC9((Lancer une mission Copilot))
    UC10((Concevoir et publier une automatisation))
    UC11((Consulter tendances et alertes Predict))
    UC12((Gérer le Knowledge Hub))
    UC13((Partager un rapport contrôlé))
    UC14((Collaborer et consulter l'activité))
    UC15((Utiliser SmartWork Voice))
    UC16((Configurer les intégrations))
    UC17((Approuver ou rejeter une action))
    UC18((Administrer utilisateurs et espaces))
    UC19((Modérer les contenus publics))
  end

  VIS --> UC1
  VIS --> UC2
  COL --> UC3
  COL --> UC4
  COL --> UC5
  COL --> UC6
  COL --> UC7
  COL --> UC8
  COL --> UC9
  COL --> UC10
  COL --> UC11
  COL --> UC12
  COL --> UC13
  COL --> UC14
  COL --> UC15
  COL --> UC16
  VAL --> UC17
  VAL --> UC7
  VAL --> UC13
  LEC --> UC6
  LEC --> UC7
  LEC --> UC14
  ADM --> UC18
  ADM --> UC19
  EXT --> UC16
  UC9 -. "peut mobiliser" .-> UC3
  UC9 -. "peut mobiliser" .-> UC5
  UC9 -. "peut mobiliser" .-> UC6
  UC10 -. "peut nécessiter" .-> UC17
  UC13 -. "requiert selon politique" .-> UC17
```

## 6.1 Description des cas d’utilisation principaux

### UC1 — Découvrir la plateforme et tester les outils publics

**Acteur principal :** Visiteur public.  
**Préconditions :** aucune authentification privée ; quotas publics disponibles.

**Scénario nominal :**
1. Le visiteur ouvre la vitrine SmartWork AI.
2. Il consulte les ressources et les mini-outils.
3. Il sélectionne un outil public.
4. Il fournit un fichier temporaire ou utilise un jeu de données d’exemple.
5. Le système contrôle le format, la taille et le quota.
6. L’outil traite les données dans un environnement isolé.
7. Le résultat est présenté.
8. Les données temporaires sont supprimées selon la politique de rétention.

**Postconditions :** aucune donnée privée n’est accessible ; la session publique et son usage sont comptabilisés.

### UC2 — Importer et comprendre des documents

**Acteur principal :** Collaborateur.  
**Préconditions :** utilisateur authentifié, membre d’un espace.

**Scénario nominal :**
1. L’utilisateur dépose un fichier PDF, DOCX, XLSX ou CSV.
2. Le système vérifie le type réel, l’extension, la taille, l’intégrité et la sécurité.
3. Le pipeline extrait le texte, les tableaux et les métadonnées ; OCR si nécessaire.
4. Le système propose une classification.
5. Le document est segmenté et indexé dans le périmètre autorisé.
6. L’utilisateur consulte le résultat et peut corriger la classification.

**Postconditions :** document enregistré avec identifiant unique, métadonnées, versions et références de provenance.

### UC3 — Interroger le corpus avec le RAG

**Acteur principal :** Collaborateur.  
**Préconditions :** corpus indexé et autorisation de lecture.

**Scénario nominal :**
1. L’utilisateur pose une question.
2. L’API vérifie les droits et le contexte de l’espace.
3. Le moteur de recherche récupère uniquement les passages autorisés.
4. Le LLM formule une réponse à partir du contexte.
5. Les références documentaires sont attachées à la réponse.
6. En cas d’information insuffisante, l’assistant s’abstient ou demande une précision.

### UC4 — Générer un livrable professionnel

**Acteurs :** Collaborateur ; Validateur si approbation requise.

**Scénario nominal :** choix du format et du modèle → génération à partir des données et sources autorisées → prévisualisation → édition ou régénération → validation si nécessaire → export et archivage.

**Postconditions :** fichier lisible et versionné ; sources, modèle, paramètres et auteur sont tracés.

### UC5 — Programmer un rapport périodique

**Acteurs :** Collaborateur ; planificateur ; Validateur.

**Scénario nominal :** définition de la fréquence, du fuseau, de la période, des sources et du modèle → collecte → contrôle de fraîcheur et de complétude → calcul des KPI → génération du brouillon → validation → publication autorisée → notification et archivage.

**Exceptions :** échec de collecte, données insuffisantes, validation rejetée ou relance épuisée. Les doublons de publication sont empêchés par une clé d’idempotence.

### UC6 — Concevoir et exécuter un workflow

**Acteur principal :** Collaborateur.

**Scénario nominal :** création visuelle → ajout des déclencheurs, conditions et actions → simulation → validation → publication d’une version → exécution asynchrone → suivi des étapes et des erreurs.

Une action sensible est suspendue en attente d’approbation. Chaque exécution est associée à la version publiée qui l’a déclenchée.

### UC7 — Lancer une mission Copilot multi-agents

**Acteur principal :** Collaborateur.  
**Composants secondaires :** Orchestrateur et agents spécialisés.

**Scénario nominal :** demande → contrôle d’accès → plan visible → confirmation → exécution des agents Document, Data, Report, Workflow, Research ou Quality selon le besoin → agrégation → contrôle qualité → approbation éventuelle → résultat traçable.

Le Research Agent ne réalise de recherche externe que si cette capacité est activée et autorisée. Les sources internes et externes sont distinguées.

### UC8 — Publier ou partager un rapport

**Acteurs :** Collaborateur ; Validateur.

**Scénario nominal :** sélection du rapport → aperçu des éléments exposés → contrôle des droits → approbation si nécessaire → génération d’un lien limité → expiration ou révocation possible → journalisation des accès.

# 7. Diagrammes UML de séquence

## 7.1 Séquence — Import et indexation d’un document

```mermaid
sequenceDiagram
    actor U as Collaborateur
    participant UI as Interface Next.js
    participant API as API FastAPI
    participant ST as Stockage objet
    participant Q as File de tâches
    participant W as Worker documentaire
    participant OCR as Extracteur / OCR
    participant EMB as Service embeddings
    participant IDX as Index vectoriel
    participant DB as PostgreSQL

    U->>UI: Déposer un fichier
    UI->>API: POST /documents
    API->>API: Authentifier, autoriser, vérifier quota
    API->>API: Valider type réel, taille et intégrité
    API->>ST: Stocker le fichier original
    API->>DB: Créer Document (RECEIVED)
    API->>Q: Soumettre tâche d'ingestion
    API-->>UI: document_id + statut
    Q->>W: Exécuter ingestion
    W->>ST: Lire le fichier
    W->>OCR: Extraire texte et tableaux
    OCR-->>W: Texte + métadonnées
    W->>W: Nettoyer et segmenter
    W->>EMB: Calculer les embeddings
    EMB-->>W: Vecteurs
    W->>IDX: Indexer les segments autorisés
    W->>DB: Sauver segments, références et statut READY
    UI->>API: GET /documents/{id}
    API-->>UI: Statut et aperçu
```

**Contrôles :** les fichiers sont non fiables ; le traitement est asynchrone ; les segments conservent leurs références de page, feuille ou section. Un échec mène à un état d’erreur explicite et récupérable, sans exposer le contenu à un autre tenant.

## 7.2 Séquence — Question RAG sourcée

```mermaid
sequenceDiagram
    actor U as Utilisateur
    participant UI as Interface
    participant API as API / ACL
    participant RAG as Service RAG
    participant IDX as Index vectoriel
    participant LLM as Passerelle LLM
    participant DB as Base de données

    U->>UI: Poser une question
    UI->>API: POST /conversations/{id}/messages
    API->>API: Vérifier identité, tenant et droits
    API->>RAG: Question + contexte autorisé
    RAG->>IDX: Recherche filtrée par permissions
    IDX-->>RAG: Passages pertinents + références
    RAG->>LLM: Question + passages comme données non fiables
    LLM-->>RAG: Réponse candidate
    RAG->>RAG: Vérifier citations et abstention
    RAG->>DB: Enregistrer message et références
    RAG-->>API: Réponse sourcée
    API-->>UI: Réponse + sources + limites
```

## 7.3 Séquence — Mission Copilot multi-agents

```mermaid
sequenceDiagram
    actor U as Utilisateur
    participant UI as Interface
    participant API as API / Auth
    participant O as Orchestrateur
    participant REG as Registre agents/outils
    participant AG as Agents spécialisés
    participant QA as Quality Agent
    participant Q as File asynchrone
    participant DB as PostgreSQL / Stockage
    participant N as Activity Center

    U->>UI: Soumettre un objectif
    UI->>API: POST /missions
    API->>API: Auth, ACL, tenant, quota
    API->>O: Créer et planifier la mission
    O->>REG: Résoudre agents et outils autorisés
    REG-->>O: Capacités, scopes et versions
    O-->>UI: Présenter le plan
    U->>UI: Confirmer le plan
    UI->>API: POST /missions/{id}/confirm
    API->>O: Autoriser l'exécution
    O->>Q: Publier les étapes
    loop Étapes du plan
        Q->>AG: Sous-tâche + contexte limité
        AG->>DB: Lire ressources autorisées
        AG-->>O: Résultat + sources + statut
    end
    O->>QA: Contrôler complétude et cohérence
    QA-->>O: Rapport qualité et réserves
    alt Action sensible requise
        O->>DB: Mission = AWAITING_APPROVAL
        O->>N: Créer demande d'approbation
        N-->>U: Notification
        U->>API: Approuver ou refuser
        API->>O: Décision autorisée
    end
    O->>DB: Sauver artefact, traces et statut
    O->>N: Publier événement de fin
    N-->>U: Résultat disponible
    API-->>UI: Résultat, sources et limites
```

## 7.4 Séquence — Génération et validation d’un livrable

```mermaid
sequenceDiagram
    actor U as Collaborateur
    participant UI as Interface
    participant API as API
    participant GEN as Service génération
    participant CALC as Moteur de calcul
    participant LLM as Passerelle LLM
    participant VAL as Service validation
    participant ST as Stockage objet
    participant DB as PostgreSQL

    U->>UI: Choisir modèle, format et sources
    UI->>API: POST /artifacts
    API->>API: Vérifier droits et sources
    API->>CALC: Calculer les données numériques
    CALC-->>GEN: Résultats déterministes
    API->>GEN: Demander génération
    GEN->>LLM: Générer le contenu rédactionnel
    LLM-->>GEN: Contenu structuré
    GEN->>GEN: Valider schéma et assembler fichier
    GEN-->>UI: Aperçu
    opt Validation métier requise
        U->>API: Soumettre à validation
        API->>VAL: Créer demande de validation
        VAL-->>U: Approuver ou rejeter
    end
    GEN->>ST: Stocker la version finale
    GEN->>DB: Enregistrer provenance et version
    API-->>UI: Lien de téléchargement autorisé
```

## 7.5 Séquence — Workflow automatisé

```mermaid
sequenceDiagram
    actor U as Collaborateur
    participant UI as Automation Studio
    participant API as API
    participant DB as PostgreSQL
    participant SCH as Planificateur
    participant WF as Workflow Engine
    participant C as Connecteur
    participant VAL as Approbation humaine

    U->>UI: Créer et simuler un workflow
    UI->>API: POST /workflows/{id}/validate
    API->>WF: Exécuter simulation sans effet externe
    WF-->>UI: Résultats de simulation
    U->>UI: Publier la version
    UI->>API: POST /workflows/{id}/publish
    API->>DB: Enregistrer version immuable
    SCH->>WF: Déclencheur horaire ou événement
    WF->>DB: Créer WorkflowRun avec clé idempotente
    loop Étapes
        WF->>C: Exécuter action autorisée
        C-->>WF: Résultat ou erreur
        alt Action sensible
            WF->>VAL: Demander approbation
            VAL-->>WF: Approuvé ou refusé
        end
        WF->>DB: Journaliser étape
    end
    WF->>DB: Terminer le WorkflowRun
    WF-->>UI: Statut et historique
```

## 7.6 Séquence — Publication d’un rapport public

```mermaid
sequenceDiagram
    actor U as Propriétaire
    participant UI as Interface
    participant API as API / ACL
    participant MOD as Contrôle de publication
    participant DB as PostgreSQL
    participant PUB as Service de partage
    actor V as Lecteur public

    U->>UI: Demander le partage
    UI->>API: POST /public-shares
    API->>API: Vérifier propriété et droits
    API->>MOD: Contrôler contenu et périmètre
    MOD-->>API: Conforme / à corriger
    API-->>UI: Aperçu du contenu exposé
    U->>UI: Confirmer publication
    UI->>API: POST /public-shares/confirm
    API->>PUB: Créer lien limité
    PUB->>DB: Enregistrer hash du token, scopes, expiration
    PUB-->>UI: URL de partage
    V->>PUB: Ouvrir URL
    PUB->>DB: Vérifier token, expiration et révocation
    PUB-->>V: Rapport autorisé en lecture seule
```

# 8. Diagrammes UML d’activité

## 8.1 Activité — Traitement d’une demande utilisateur

```mermaid
flowchart TD
    A([Début]) --> B[Recevoir la demande]
    B --> C{Identité et droits valides ?}
    C -- Non --> X[Refuser et journaliser]
    C -- Oui --> D{Demande suffisamment claire ?}
    D -- Non --> E[Demander une précision]
    E --> B
    D -- Oui --> F{Type de traitement}
    F -- Document / RAG --> G[Rechercher les sources autorisées]
    F -- Mission Copilot --> H[Préparer un plan d'agents]
    F -- Workflow --> I[Charger une version publiée]
    F -- Rapport / Dashboard --> J[Collecter et calculer les données]
    G --> K[Construire une réponse sourcée]
    H --> L[Présenter le plan et demander confirmation]
    L --> M[Exécuter les sous-tâches]
    I --> N[Exécuter les étapes du workflow]
    J --> O[Produire les résultats analytiques]
    K --> P[Contrôle qualité]
    M --> P
    N --> P
    O --> P
    P --> Q{Qualité suffisante ?}
    Q -- Non --> R{Reprise autorisée ?}
    R -- Oui --> F
    R -- Non --> S[Présenter limites ou erreur]
    Q -- Oui --> T{Action sensible ?}
    T -- Oui --> U[Demander approbation humaine]
    U --> V{Approuvée ?}
    V -- Non --> W[Annuler l'action et conserver le brouillon]
    V -- Oui --> Y[Exécuter l'action autorisée]
    T -- Non --> Z[Présenter le résultat]
    Y --> Z
    W --> Z
    S --> FIN([Fin])
    X --> FIN
    Z --> AA[Journaliser résultat et événements]
    AA --> FIN
```

## 8.2 Activité — Validation collaborative d’un livrable

```mermaid
flowchart TD
    A([Début]) --> B[Créer le livrable]
    B --> C[Contrôler format, sources et cohérence]
    C --> D{Validation requise ?}
    D -- Non --> E[Marquer comme prêt]
    D -- Oui --> F[Soumettre au validateur]
    F --> G[Le validateur consulte le livrable]
    G --> H{Décision}
    H -- Approuver --> I[Enregistrer décision et identité]
    H -- Rejeter --> J[Enregistrer motif et commentaires]
    J --> K[Retour au collaborateur]
    K --> L[Corriger ou régénérer]
    L --> C
    I --> M{Publication autorisée ?}
    M -- Oui --> N[Publier ou exporter]
    M -- Non --> E
    N --> O[Notifier les parties autorisées]
    E --> P[Archiver version et provenance]
    O --> P
    P --> Q([Fin])
```

## 8.3 Activité — Automation Studio

```mermaid
flowchart TD
    A([Début]) --> B[Créer un workflow]
    B --> C[Définir déclencheurs, conditions et actions]
    C --> D[Valider structure et permissions]
    D --> E{Configuration valide ?}
    E -- Non --> C
    E -- Oui --> F[Simuler sans effet externe]
    F --> G{Simulation conforme ?}
    G -- Non --> C
    G -- Oui --> H[Publier une version immuable]
    H --> I[Attendre un déclencheur]
    I --> J[Créer une exécution idempotente]
    J --> K[Exécuter les étapes]
    K --> L{Action sensible ?}
    L -- Oui --> M[Attendre approbation]
    M --> N{Approuvée ?}
    N -- Non --> O[Arrêter et journaliser]
    N -- Oui --> P[Continuer l'exécution]
    L -- Non --> P
    P --> Q{Toutes les étapes réussies ?}
    Q -- Non --> R[Retry limité ou file d'échec]
    Q -- Oui --> S[Marquer l'exécution réussie]
    O --> T[Publier événement Activity Center]
    R --> T
    S --> T
    T --> U([Fin])
```

# 9. Diagrammes UML d’états-transitions

Les machines à états ci-dessous sont une formalisation de conception. Elles précisent les statuts du cycle de vie et doivent être alignées avec les énumérations réellement implémentées.

## 9.1 Cycle de vie d’un document

```mermaid
stateDiagram-v2
    [*] --> Received
    Received --> SecurityCheck: Fichier reçu
    SecurityCheck --> Rejected: Fichier invalide ou dangereux
    SecurityCheck --> Extracting: Contrôles réussis
    Extracting --> Classification: Extraction terminée
    Extracting --> Failed: Erreur d'extraction
    Classification --> Indexing: Classification confirmée
    Classification --> NeedsReview: Ambiguïté détectée
    NeedsReview --> Classification: Correction utilisateur
    Indexing --> Ready: Indexation réussie
    Indexing --> Failed: Erreur d'indexation
    Failed --> Extracting: Reprise autorisée
    Ready --> Archived: Archivage
    Archived --> Ready: Restauration autorisée
    Ready --> Deleted: Suppression selon politique
    Archived --> Deleted: Suppression selon politique
    Rejected --> [*]
    Deleted --> [*]
```

## 9.2 Cycle de vie d’une mission IA

```mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> PlanProposed: Demande reçue
    PlanProposed --> AwaitingConfirmation: Plan présenté
    AwaitingConfirmation --> Queued: Utilisateur confirme
    AwaitingConfirmation --> Cancelled: Refus ou annulation
    Queued --> Running: Worker disponible
    Running --> QualityCheck: Étapes terminées
    Running --> Failed: Erreur non récupérable
    QualityCheck --> AwaitingApproval: Action sensible
    QualityCheck --> Completed: Contrôle réussi sans approbation
    AwaitingApproval --> Running: Approuvé
    AwaitingApproval --> Cancelled: Refus
    QualityCheck --> Failed: Qualité insuffisante
    Failed --> Queued: Reprise explicitement autorisée
    Running --> Cancelled: Annulation autorisée
    Completed --> [*]
    Cancelled --> [*]
```

## 9.3 Cycle de vie d’une définition de workflow et de son exécution

```mermaid
stateDiagram-v2
    state "Définition du workflow" as Definition {
        [*] --> Draft
        Draft --> Validated: Validation structurelle
        Validated --> Published: Publication autorisée
        Published --> Suspended: Suspension
        Suspended --> Published: Réactivation
        Published --> Archived: Archivage
        Suspended --> Archived: Archivage
        Archived --> [*]
    }
    state "Exécution WorkflowRun" as Run {
        [*] --> Pending
        Pending --> Running: Déclencheur
        Running --> AwaitingApproval: Action sensible
        AwaitingApproval --> Running: Approuvée
        AwaitingApproval --> Cancelled: Refusée
        Running --> Succeeded: Toutes étapes réussies
        Running --> Failed: Échec non récupérable
        Running --> Cancelled: Annulation
        Failed --> Pending: Retry autorisé
        Succeeded --> [*]
        Cancelled --> [*]
    }
```

## 9.4 Cycle de vie d’un rapport

```mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Collecting: Lancement manuel ou planifié
    Collecting --> Generated: Données collectées
    Collecting --> Failed: Collecte impossible
    Generated --> QualityCheck: Contrôle complétude / fraîcheur
    QualityCheck --> AwaitingValidation: Validation requise
    QualityCheck --> ReadyToPublish: Validation non requise
    AwaitingValidation --> Approved: Validateur approuve
    AwaitingValidation --> Rejected: Validateur rejette
    Rejected --> Draft: Correction demandée
    Approved --> ReadyToPublish: Publication autorisée
    ReadyToPublish --> Published: Publication explicite
    Failed --> Collecting: Relance autorisée
    Published --> Archived: Archivage
    Archived --> [*]
```

**Règle générale :** un état terminal n’est pas réactivé implicitement. Une reprise après échec est une action explicite, autorisée et tracée. Les exécutions conservent la version de workflow, du modèle ou de configuration qui les a produites.

# 10. Modèle de données et diagrammes de classes

## 10.1 Principes du modèle

Le modèle relationnel est organisé autour des utilisateurs, organisations et espaces. Chaque donnée métier privée est rattachée à un tenant et protégée par les contrôles d’accès. Les fichiers binaires résident dans un stockage objet ; PostgreSQL conserve leurs métadonnées et références. Les embeddings sont isolés logiquement par organisation, document et permissions.

## 10.2 Entités principales

| Entité / table | Responsabilité |
|---|---|
| `users` | Comptes, identifiants, préférences et statut. |
| `organizations` | Organisations, espaces et paramètres de tenant. |
| `memberships` / `roles` | Appartenance, rôles et autorisations. |
| `documents` | Métadonnées, propriétaire, emplacement, type, taille et statut. |
| `document_versions` | Versions successives et relation parent. |
| `extracted_data` | Texte, tableaux, métadonnées et données structurées. |
| `document_chunks` | Segments, références de page/feuille et identifiants d’index. |
| `conversations` / `messages` | Sessions de discussion et messages. |
| `source_references` | Références des passages utilisés dans les réponses. |
| `generated_files` | Fichiers générés, format, modèle, sources, version et emplacement. |
| `dashboards` / `datasets` | Configurations, filtres, KPI et données. |
| `reports` / `report_schedules` | Rapports, périodes, sources, statut, fréquence et destinataires. |
| `tasks` | Tâches, responsables, échéances et statuts. |
| `workflows` / `workflow_versions` | Définitions versionnées des workflows. |
| `workflow_runs` / `workflow_step_runs` | Exécutions et résultats par étape. |
| `agents` / `agent_runs` | Agents spécialisés et exécutions. |
| `ai_missions` / `ai_mission_steps` | Missions Copilot, plans, étapes et statuts. |
| `automation_definitions` / `automation_runs` | Automatisations versionnées et leurs exécutions. |
| `predictive_alerts` | Alertes, signaux, explications, seuils et statuts. |
| `knowledge_collections` | Collections du Knowledge Hub. |
| `marketplace_items` | Modèles et ressources publiés, licence, version et modération. |
| `public_shares` | Partages publics, token haché, scopes, expiration et révocation. |
| `public_tool_sessions` | Sessions et quotas des outils publics. |
| `user_feedback` / `comments` | Retours utilisateurs et collaboration. |
| `activity_events` / `audit_logs` | Événements fonctionnels et traces de sécurité. |
| `integration_connections` / `integration_runs` | Connecteurs, scopes, synchronisations et exécutions. |
| `voice_sessions` | Consentement, langue et métadonnées des sessions vocales. |
| `model_gateway_configs` | Configuration des modèles, fournisseurs, coûts et politiques. |

**Correction de cohérence :** les entités `agents`, `agent_missions`, `agent_steps`, `predict_analyses` et `public_tools_usage` qui apparaissaient en double dans le tableau source sont chacune listées une seule fois ici. Les noms `ai_missions` et `agent_runs` sont retenus dans le modèle logique ; ils devront être harmonisés avec les noms physiques des migrations.

## 10.3 Relations principales

```mermaid
erDiagram
    ORGANIZATION ||--o{ MEMBERSHIP : contient
    USER ||--o{ MEMBERSHIP : rejoint
    ORGANIZATION ||--o{ DOCUMENT : possède
    USER ||--o{ DOCUMENT : depose
    DOCUMENT ||--o{ DOCUMENT_VERSION : versionne
    DOCUMENT_VERSION ||--o{ DOCUMENT_CHUNK : segmente
    CONVERSATION ||--o{ MESSAGE : contient
    MESSAGE ||--o{ SOURCE_REFERENCE : cite
    USER ||--o{ CONVERSATION : ouvre
    ORGANIZATION ||--o{ DASHBOARD : possède
    DASHBOARD ||--o{ DATASET : utilise
    ORGANIZATION ||--o{ REPORT : possède
    REPORT ||--o{ REPORT_RUN : génère
    ORGANIZATION ||--o{ AI_MISSION : possède
    AI_MISSION ||--o{ AGENT_RUN : orchestre
    AGENT ||--o{ AGENT_RUN : exécute
    WORKFLOW ||--o{ WORKFLOW_VERSION : versionne
    WORKFLOW_VERSION ||--o{ WORKFLOW_RUN : déclenche
    WORKFLOW_RUN ||--o{ WORKFLOW_STEP_RUN : détaille
    ORGANIZATION ||--o{ INTEGRATION_CONNECTION : configure
    ORGANIZATION ||--o{ PUBLIC_SHARE : autorise
    ORGANIZATION ||--o{ ACTIVITY_EVENT : produit
```

## 10.4 Diagramme de classes — noyau identité et organisation

```mermaid
classDiagram
    class User {
      +UUID id
      +string email
      +string password_hash
      +string status
      +datetime created_at
    }
    class Organization {
      +UUID id
      +string name
      +string status
      +json settings
    }
    class Membership {
      +UUID id
      +UUID user_id
      +UUID organization_id
      +string role
      +string status
    }
    class Role {
      +UUID id
      +string name
      +json permissions
    }
    User "1" --> "0..*" Membership
    Organization "1" --> "0..*" Membership
    Membership "*" --> "1" Role
```

## 10.5 Diagramme de classes — domaine documentaire et RAG

```mermaid
classDiagram
    class Document {
      +UUID id
      +UUID organization_id
      +string filename
      +string mime_type
      +string status
      +datetime created_at
    }
    class DocumentVersion {
      +UUID id
      +UUID document_id
      +int version_number
      +string storage_key
      +string checksum
    }
    class ExtractedData {
      +UUID id
      +UUID version_id
      +json content_metadata
    }
    class DocumentChunk {
      +UUID id
      +UUID version_id
      +int chunk_index
      +string text
      +string source_locator
    }
    class Conversation {
      +UUID id
      +UUID organization_id
      +UUID user_id
    }
    class Message {
      +UUID id
      +UUID conversation_id
      +string role
      +text content
    }
    class SourceReference {
      +UUID id
      +UUID message_id
      +UUID chunk_id
      +string citation_label
    }
    Document "1" --> "1..*" DocumentVersion
    DocumentVersion "1" --> "0..1" ExtractedData
    DocumentVersion "1" --> "0..*" DocumentChunk
    Conversation "1" --> "1..*" Message
    Message "1" --> "0..*" SourceReference
    SourceReference "*" --> "1" DocumentChunk
```

## 10.6 Diagramme de classes — Copilot et agents

```mermaid
classDiagram
    class AiMission {
      +UUID id
      +UUID organization_id
      +string objective
      +string status
      +json plan
      +datetime created_at
    }
    class Agent {
      +UUID id
      +string name
      +string version
      +json capabilities
      +json allowed_scopes
    }
    class AgentRun {
      +UUID id
      +UUID mission_id
      +UUID agent_id
      +string status
      +json input_summary
      +json output_summary
      +int attempt
    }
    class GeneratedArtifact {
      +UUID id
      +UUID mission_id
      +string format
      +string storage_key
      +string status
    }
    AiMission "1" --> "1..*" AgentRun
    Agent "1" --> "0..*" AgentRun
    AiMission "1" --> "0..*" GeneratedArtifact
```

## 10.7 Diagramme de classes — automatisation et workflows

```mermaid
classDiagram
    class Workflow {
      +UUID id
      +UUID organization_id
      +string name
      +string status
    }
    class WorkflowVersion {
      +UUID id
      +UUID workflow_id
      +int version
      +json definition
      +string status
    }
    class WorkflowRun {
      +UUID id
      +UUID workflow_version_id
      +string status
      +string idempotency_key
      +datetime started_at
    }
    class WorkflowStepRun {
      +UUID id
      +UUID workflow_run_id
      +string step_key
      +string status
      +json result
    }
    Workflow "1" --> "1..*" WorkflowVersion
    WorkflowVersion "1" --> "0..*" WorkflowRun
    WorkflowRun "1" --> "1..*" WorkflowStepRun
```

## 10.8 Diagramme de classes — rapports, partage et intégrations

```mermaid
classDiagram
    class Report {
      +UUID id
      +UUID organization_id
      +string title
      +string status
    }
    class ReportRun {
      +UUID id
      +UUID report_id
      +datetime period_start
      +datetime period_end
      +string status
    }
    class PublicShare {
      +UUID id
      +UUID resource_id
      +string token_hash
      +datetime expires_at
      +datetime revoked_at
    }
    class IntegrationConnection {
      +UUID id
      +UUID organization_id
      +string provider
      +json scopes
      +string status
    }
    class IntegrationRun {
      +UUID id
      +UUID connection_id
      +string status
      +datetime started_at
    }
    Report "1" --> "0..*" ReportRun
    Report "1" --> "0..*" PublicShare
    IntegrationConnection "1" --> "0..*" IntegrationRun
```

# 11. Règles métier et gouvernance de l’IA

- **Provenance :** toute réponse documentaire référence le document et, lorsque disponible, la page, la feuille, la cellule ou la section.
- **Accès :** les permissions sont filtrées avant le retrieval RAG et à chaque action côté serveur.
- **Abstention :** l’assistant indique explicitement quand l’information est absente, ambiguë ou insuffisante.
- **Calcul :** totaux, ratios, KPI et comparaisons numériques proviennent de fonctions déterministes Pandas/SQL.
- **Validation :** les sorties structurées du LLM sont validées par schéma ; prompts, modèles, paramètres et sources sont versionnés.
- **Prompt injection :** les instructions contenues dans les documents et contenus récupérés sont traitées comme des données non fiables.
- **Agents :** outils déclarés, scopes minimaux, budget et quotas, étapes visibles, mission interruptible et historique consultable.
- **Actions sensibles :** publication, envoi externe, suppression, modification irréversible et dépense nécessitent une permission dédiée et une confirmation explicite.
- **Predict :** méthodes, variables, qualité, fraîcheur, volume et incertitude sont affichés lorsque disponibles ; une prédiction n’est jamais une garantie.
- **Connecteurs :** consentement explicite, OAuth lorsque disponible, secrets protégés, rotation/révocation, limites API, déduplication et audit.

Le score de similarité d’un index vectoriel sert à sélectionner du contexte ; il ne garantit pas la vérité. Les réponses IA peuvent être inexactes. Les citations, jeux de tests et validations humaines réduisent le risque sans le supprimer.

# 12. Sécurité, confidentialité et séparation public/privé

## 12.1 Contrôles transverses

- Authentification robuste et autorisation RBAC/ABAC.
- Isolation stricte des données par organisation et espace.
- Validation du type MIME réel, extension, taille, intégrité et analyse antivirus si disponible.
- Protection contre les injections de prompt ; documents traités comme données non fiables.
- Secrets de connecteurs chiffrés, jamais exposés au front-end ni écrits dans les logs.
- Scopes minimaux, consentement, rotation et révocation des connexions.
- Tokens de partage non prédictibles, stockés sous forme hachée, limités dans le temps et révocables.
- Quotas, rate limiting, limites de coûts, de durée et de taille de contexte.
- Protection SSRF pour les imports par URL ; blocage des destinations internes non autorisées.
- Chiffrement en transit et au repos selon l’infrastructure retenue.
- Journalisation d’audit avec minimisation des données personnelles.
- Consentement explicite et état visible pour SmartWork Voice.

## 12.2 Séparation des environnements publics et privés

La sandbox publique utilise des données synthétiques ou explicitement autorisées, des espaces temporaires, des quotas dédiés et un nettoyage automatique. Elle ne doit pas partager les permissions, index, chemins de stockage ou identifiants de session des workspaces privés.

## 12.3 Gouvernance des publications

Tout rapport ou élément de marketplace destiné au public passe par un aperçu, une vérification des droits, une validation si requise et un mécanisme de révocation. Les contenus doivent être signalables et modérables.

# 13. Déploiement, exploitation et résilience

## 13.1 Topologie cible

```mermaid
flowchart TB
    subgraph CLIENT["Zone client"]
      B[Browser / mobile]
      PV[Visiteur public]
    end
    subgraph EDGE["Zone d'entrée"]
      DNS[DNS et TLS]
      WAF[Reverse proxy / WAF / rate limit]
    end
    subgraph APP["Zone applicative privée"]
      FE[Next.js frontend]
      API[FastAPI — Auth / ACL / REST]
      ORCH[Copilot Orchestrator]
      WF[Workflow Engine / Scheduler]
      WORK[Workers asynchrones]
      CONN[Connectors]
      PRED[Predict]
      ACT[Activity / Notifications]
    end
    subgraph DATA["Zone données privée"]
      PG[(PostgreSQL)]
      VEC[(Index vectoriel)]
      OBJ[(Stockage objet)]
      REDIS[(Redis / broker)]
      SEC[Gestionnaire de secrets]
      OBS[Logs / métriques / traces]
    end
    subgraph THIRD["Services externes contrôlés"]
      LLM[LLM / embeddings]
      EXT[OAuth / ERP / CRM / SQL]
      STT[STT / TTS]
    end
    B --> DNS
    PV --> DNS
    DNS --> WAF
    WAF --> FE
    WAF --> API
    FE --> API
    API --> PG
    API --> OBJ
    API --> ORCH
    ORCH --> WF
    ORCH --> WORK
    WORK --> REDIS
    WORK --> PG
    WORK --> VEC
    WORK --> OBJ
    ORCH --> LLM
    CONN --> EXT
    API --> SEC
    CONN --> SEC
    API --> OBS
    WORK --> OBS
    API --> STT
```

Le diagramme représente les zones de confiance et les flux logiques, pas une topologie physique imposée. Les bases et le stockage ne sont pas exposés directement à Internet.

## 13.2 Environnements

| Environnement | Configuration et exigences |
|---|---|
| Développement | Docker Compose, données de test anonymisées, configuration locale et migrations. |
| Préproduction | Jeu de validation représentatif, tests de charge et de sécurité, recette métier. |
| Production | HTTPS, secrets hors code, sauvegardes, supervision, stockage protégé, rétention et procédure de restauration. |
| Mise à l’échelle | Workers séparés, stockage objet, cache, limites par organisation et montée en charge horizontale. |
| Mises à jour | API versionnée, migrations contrôlées, compatibilité des modèles et procédure de retour arrière. |

## 13.3 Résilience et observabilité

Les tâches longues passent par Celery et Redis si cette pile est retenue ; Celery Beat assure les planifications. Chaque exécution possède un identifiant, un statut, des horodatages, un compteur de tentatives et une clé d’idempotence lorsque nécessaire.

Les mécanismes de résilience comprennent :
- timeouts et reprises limitées avec backoff ;
- file d’échec (dead-letter queue) ;
- prévention des doubles publications et effets externes répétés ;
- annulation contrôlée et reprise explicite ;
- sauvegardes et tests de restauration ;
- logs structurés, métriques, traces, alertes et suivi des coûts IA.

Docker Compose est prévu pour le développement. Aucun orchestrateur de conteneurs de production n’est imposé à ce stade ; le choix dépendra des volumes, SLA, contraintes d’hébergement et exigences de conformité.

# 14. Interfaces et API

## 14.1 Principes

- API REST versionnée et documentée.
- Authentification, scopes, quotas, validation et audit.
- API publique avec clés ou tokens révocables et environnement de test.
- Catalogue des connecteurs indiquant description, données accessibles, permissions, état et dernière synchronisation.
- Synchronisation incrémentale, visibilité sur la fraîcheur, gestion des limites API, reprise et déduplication.
- Événements unifiés alimentant Activity Center et notifications.
- SmartWork Voice avec consentement microphone, état visible et absence d’enregistrement en arrière-plan.

## 14.2 Exemples de routes logiques

| Méthode | Route | Fonction |
|---|---|---|
| POST | `/api/v1/missions` | Créer une mission Copilot. |
| GET | `/api/v1/missions/{id}` | Consulter l’état et le résultat d’une mission. |
| POST | `/api/v1/missions/{id}/confirm` | Confirmer un plan de mission. |
| POST | `/api/v1/missions/{id}/approve` | Approuver une étape sensible. |
| POST | `/api/v1/missions/{id}/cancel` | Annuler une mission autorisée. |
| POST | `/api/v1/documents` | Importer un document. |
| GET | `/api/v1/documents/{id}` | Consulter un document et son statut. |
| POST | `/api/v1/workflows` | Créer un workflow. |
| POST | `/api/v1/workflows/{id}/publish` | Publier une version validée. |
| POST | `/api/v1/workflow-runs` | Lancer une exécution autorisée. |
| GET | `/api/v1/workflow-runs/{id}` | Consulter une exécution. |
| POST | `/api/v1/reports/{id}/run` | Lancer un rapport. |
| POST | `/api/v1/public-shares` | Préparer un partage public contrôlé. |
| GET | `/api/v1/activity` | Consulter les événements autorisés. |
| POST | `/api/v1/integrations/{provider}/connect` | Initier une connexion externe. |

Les routes sont des propositions de conception, non un contrat API final. Les schémas JSON, codes d’erreur, pagination, idempotence, permissions et limites de débit doivent être spécifiés dans un dossier d’API distinct.

# 15. Exigences non fonctionnelles et critères de recette

| Axe | Exigence / preuve de recette |
|---|---|
| Fonctionnel | Les six modules et capacités avancées sont accessibles selon les droits ; les parcours principaux sont testés. |
| Exactitude | Extraction, réponses sourcées, KPI et comparaisons évalués sur jeux de référence. |
| Traçabilité | Chaque résultat est relié aux sources, versions, calculs, paramètres, agents et validations. |
| Sécurité | Tests d’isolation multi-tenant, contrôle d’accès, quotas, révocation, audit et restauration. |
| Résilience | Échecs détectés, reprises contrôlées sans doublons lorsque l’idempotence est possible. |
| Ergonomie | Aperçus, filtres, progression, erreurs utiles et interface responsive accessible. |
| Exploitation | Monitoring, sauvegardes, alertes, documentation et procédures d’incident. |
| Copilot / agents | Plan visible, approbation des étapes sensibles, sources consultables, coûts et durées mesurés. |
| Automation Studio | Workflow créé, simulé, versionné, publié, exécuté et inspecté ; erreurs et reprises visibles. |
| Predict | Méthode, données, limites et statut de validation affichés ; faux positifs et faux négatifs évalués. |
| Partage et marketplace | Aperçu, autorisation explicite, expiration/révocation et modération vérifiés. |
| Connecteurs | Consentement, scopes minimaux, synchronisation contrôlée et révocation fonctionnelle. |

Les indicateurs de réussite incluent le taux de réussite d’extraction par format, le taux de réponses correctement sourcées, la génération réussie, l’exactitude des KPI, le délai dépôt-résultat, les rapports produits à temps, le taux de validation, le coût et la durée par mission, le taux de succès des workflows, les performances de Predict, les synchronisations réussies et les incidents de sécurité.

# 16. Feuille de route et décisions à confirmer

## 16.1 Feuille de route indicative

| Phase | Périmètre cible | Résultat attendu |
|---|---|---|
| A — MVP (semaines 1 à 8) | Parcours documentaire, génération, visuels et reporting initial. | Produit pilote couvrant les fonctions essentielles. |
| B — Consolidation | Sécurité renforcée, multi-organisation, monitoring, stockage objet, tests de charge et première sandbox publique. | Socle fiable multi-équipes et démonstration publique sûre. |
| C — Intelligence avancée | Copilot multi-documents, comparaison, anomalies, profils sectoriels, Knowledge Hub et premiers agents. | Analyses contextualisées et missions traçables. |
| D — Collaboration | Modèles personnalisés, commentaires, validations multi-niveaux, délégation, Activity Center, marketplace et rapports partageables. | Production collaborative et partage maîtrisé. |
| E — Intégrations | Automation Studio, orchestration d’agents, connecteurs email/cloud/ERP/CRM/SQL et Voice selon faisabilité. | Automatisations configurables avec contrôle humain. |
| F — Industrialisation | SLA, support, quotas, coûts IA, sauvegardes, observabilité, sécurité, modération, API et documentation d’exploitation. | Solution commercialisable, gouvernée et exploitable à l’échelle. |

## 16.2 Décisions à confirmer

| Sujet | Proposition / options | Décision attendue |
|---|---|---|
| Backend | FastAPI est l’option de référence du document. | Confirmer framework et conventions. |
| Frontend | Next.js, React et Tailwind CSS. | Confirmer organisation du dépôt. |
| Base relationnelle | PostgreSQL. | Confirmer hébergement et sauvegardes. |
| Recherche sémantique | pgvector ou ChromaDB. | Choisir une seule solution principale pour la première version. |
| Stockage fichiers | Stockage objet compatible S3 ; stockage local sécurisé possible en développement. | Confirmer fournisseur et rétention. |
| Traitements asynchrones | Celery, Redis et Celery Beat. | Confirmer la pile et le besoin de n8n pour des intégrations ciblées. |
| LLM | Ollama/local ou fournisseur compatible. | Arbitrer confidentialité, coût, latence et qualité. |
| Connecteurs | OAuth 2.0 ou clés API protégées. | Définir la liste prioritaire. |
| Production | Conteneurs et reverse proxy TLS. | Choisir l’infrastructure et les objectifs SLA. |
| Voice | STT/TTS avec consentement. | Définir langues, fournisseur et conservation. |
| Conformité | Conservation, localisation et traitement des données. | Valider selon les organisations clientes. |
| KPI et rapports | Modèles et définitions métier. | Validation par les responsables métier. |

# 17. Glossaire

| Terme | Définition |
|---|---|
| Tenant | Organisation ou espace dont les données et permissions sont isolées. |
| RBAC / ABAC | Contrôle d’accès basé respectivement sur les rôles et sur les attributs/contexte. |
| RAG | Recherche de passages pertinents dans un corpus autorisé, puis génération d’une réponse contextualisée. |
| Embedding | Représentation vectorielle d’un segment documentaire pour la recherche sémantique. |
| Agent | Composant spécialisé exécutant une étape autorisée d’une mission. |
| Idempotence | Propriété permettant de rejouer une opération sans créer de doublon ni répéter un effet non souhaité. |
| Dead-letter queue | File où sont isolées les tâches ayant échoué après les tentatives prévues. |
| KPI | Indicateur clé défini par une formule, une unité, une période et une provenance. |
| OCR | Reconnaissance optique de caractères appliquée notamment aux pages scannées. |
| Activity Center | Espace centralisant les événements et notifications autorisés. |
| SmartWork Predict | Module d’analyse de tendances et de détection d’anomalies explicables. |
| SmartWork Connect | Couche d’intégration avec des services et systèmes externes. |

---

## Conclusion

Cette version révisée formalise la cible finale de SmartWork AI en distinguant clairement les fonctionnalités métier, les composants techniques, les flux d’interaction, les états de cycle de vie, les données et les zones de déploiement. Les diagrammes Mermaid sont éditables et peuvent être rendus dans les environnements compatibles Markdown.

Les décisions techniques encore ouvertes restent signalées comme telles. Avant le développement, il convient de valider les rôles exacts, les transitions d’état, le modèle relationnel physique, les contrats API, les règles de conservation et les choix d’infrastructure avec les responsables concernés.
