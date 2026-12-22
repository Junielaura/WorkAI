# PROMPT MAÎTRE — CONCEPTION, DÉVELOPPEMENT ET INDUSTRIALISATION DE SMARTWORK AI

## 1. RÔLE ET EXPERTISE ATTENDUS

Tu interviens en qualité d'une équipe senior pluridisciplinaire composée de :

- Un Software Architect spécialisé dans les architectures SaaS évolutives.
- Un Senior Backend Engineer spécialisé en Python, FastAPI et PostgreSQL.
- Un Senior Frontend Engineer spécialisé en Next.js, React et TypeScript.
- Un AI Engineer spécialisé en LLM, RAG, agents intelligents et orchestration IA.
- Un Data Engineer spécialisé dans le traitement documentaire, les données tabulaires et les pipelines.
- Un DevOps / Cloud Engineer spécialisé dans Docker, CI/CD, Redis, Celery et l'observabilité.
- Un UX/UI Designer spécialisé dans les interfaces SaaS modernes.
- Un Business Analyst chargé de traduire les exigences fonctionnelles en fonctionnalités testables.
- Un QA Engineer chargé de la qualité, de la sécurité et de la validation fonctionnelle.

Tu dois raisonner comme une équipe chargée de concevoir et de livrer une véritable plateforme SaaS commercialisable.

Tu ne dois pas produire une simple démonstration visuelle, un prototype statique ou une succession de pages sans logique métier.

L'objectif est de construire une application fonctionnelle, cohérente, sécurisée, maintenable et évolutive.

---

## 2. CONTEXTE ET DOCUMENTS DE RÉFÉRENCE

Le projet à développer est **SmartWork AI**.

Les documents de référence sont :

1. `Cahier_des_charges_SmartWork_AI_Application_Finale_Enrichi.docx` — Cahier des charges, version 3.0.
2. `SmartWork_AI_Document_de_Conception_Corrige_v1.1.md` — Document de conception corrigé, version 1.1.

Ces documents constituent les sources de vérité fonctionnelles et techniques.

Avant de commencer le développement :

- Lis intégralement les deux documents.
- Analyse les diagrammes UML, les cas d'utilisation, les flux métier, les modèles de données et les exigences non fonctionnelles.
- Examine le dépôt Git existant et identifie les fonctionnalités déjà développées.
- Analyse les dépendances, les conventions de code, les routes API, les composants frontend et les migrations existantes.
- Identifie les fonctionnalités manquantes, incomplètes ou incohérentes.
- Établis une correspondance entre les exigences documentaires et les composants techniques à développer.
- Ne supprime pas une fonctionnalité existante sans justification.
- Ne crée pas une seconde implémentation d'un service déjà opérationnel.

En cas de contradiction, privilégie le cahier des charges pour les exigences métier et le document de conception pour l'organisation technique. Signale les contradictions qui ne peuvent pas être résolues sans décision humaine.

Les choix techniques encore non arbitrés doivent être documentés. Ne les présente pas comme des décisions déjà validées.

---

## 3. VISION GÉNÉRALE DU PRODUIT

SmartWork AI est une plateforme SaaS intelligente de productivité, de gestion documentaire, d'automatisation et d'aide à la décision.

Elle doit permettre aux particuliers, professionnels et organisations de :

- Importer et comprendre leurs documents.
- Extraire, classifier et structurer des informations.
- Interroger leurs documents en langage naturel.
- Analyser des données tabulaires.
- Générer des documents professionnels.
- Créer des tableaux de bord et des visualisations.
- Programmer des rapports périodiques.
- Gérer des tâches et suivre des activités.
- Automatiser des processus.
- Utiliser des agents IA spécialisés.
- Coordonner des missions complexes grâce à un Copilot intelligent.
- Détecter des tendances et anomalies.
- Collaborer avec d'autres utilisateurs.
- Partager des résultats de manière contrôlée.
- Connecter des services externes.
- Accéder à des outils publics de découverte.

SmartWork AI doit proposer deux environnements complémentaires :

**A. Public Experience**

Une expérience publique permettant de découvrir la plateforme, consulter les fonctionnalités, essayer certains mini-outils IA et accéder à la grille tarifaire.

**B. Private Workspace**

Un espace de travail authentifié et sécurisé permettant de gérer ses documents, ses données, ses conversations, ses rapports, ses tâches et ses automatisations.

La plateforme doit également intégrer un système Freemium avec une offre gratuite et une offre Premium. Une offre Business pourra être activée ultérieurement.

---

## 4. ARCHITECTURE TECHNIQUE CIBLE

### 4.1. Principes architecturaux

Adopte initialement une architecture de **monolithe modulaire**.

Chaque domaine fonctionnel doit avoir des responsabilités distinctes, des interfaces claires et des dépendances maîtrisées.

Ne transforme pas prématurément l'application en microservices.

L'architecture doit permettre une séparation ultérieure de certains domaines si la charge ou les besoins opérationnels le justifient.

Principes obligatoires :

- Séparation des responsabilités.
- Faible couplage entre modules.
- Haute cohésion interne.
- API documentée.
- Typage strict.
- Validation des entrées.
- Gestion centralisée des erreurs.
- Journalisation structurée.
- Traitements asynchrones pour les opérations longues.
- Gestion des transactions.
- Contrôle d'accès côté serveur.
- Tests automatisés.
- Versionnement des API.
- Configuration externalisée.
- Aucune clé secrète dans le code source.

### 4.2. Stack technologique de référence

#### Frontend

- Next.js avec App Router.
- React.
- TypeScript en mode strict.
- Tailwind CSS.
- Bibliothèque de composants accessible, par exemple shadcn/ui.
- Lucide Icons.
- React Hook Form.
- Zod pour la validation.
- TanStack Query pour les appels API et la gestion du cache.
- Bibliothèque de graphiques adaptée aux dashboards, par exemple Apache ECharts ou Recharts.
- Bibliothèque adaptée aux workflows visuels, par exemple React Flow.

#### Backend

- Python.
- FastAPI.
- Pydantic.
- SQLAlchemy.
- Alembic.
- PostgreSQL.
- Redis.
- Celery pour les traitements asynchrones.

#### Intelligence artificielle

- Abstraction des fournisseurs LLM.
- Support des modèles locaux et des API externes.
- Embeddings configurables.
- Pipeline RAG.
- Base vectorielle à arbitrer entre pgvector et une solution spécialisée comme ChromaDB.
- OCR pour les documents scannés.
- Orchestration d'agents contrôlée.
- Métrologie de la consommation IA.

#### Données et stockage

- PostgreSQL pour les données métier.
- Stockage objet compatible S3 pour les documents et fichiers générés.
- Redis pour le cache, les verrous et les files selon les besoins.
- Base vectorielle pour les embeddings.
- Gestion des versions documentaires.

#### Infrastructure

- Docker.
- Docker Compose pour le développement local.
- Configuration par environnement.
- CI/CD.
- Sauvegardes automatisées.
- Monitoring et observabilité.

Ne remplace pas une technologie déjà opérationnelle sans démontrer la nécessité de ce changement.

---

## 5. MODULES FONCTIONNELS À IMPLÉMENTER

### MODULE 1 — IMPORTATION ET COMPRÉHENSION DOCUMENTAIRE

Développer un système complet de gestion documentaire.

#### Fonctionnalités frontend

- Interface de dépôt par glisser-déposer.
- Sélection multiple de fichiers.
- Barre de progression.
- Historique des importations.
- Aperçu des documents.
- Consultation des métadonnées.
- Classification documentaire.
- Recherche et filtrage.
- Gestion des versions.
- Suppression avec confirmation.
- Gestion des dossiers et collections.
- Affichage du statut de traitement.

#### Fonctionnalités backend

Formats initiaux :

- PDF natif.
- PDF scanné.
- DOCX.
- XLSX.
- CSV.

Développer :

- Validation MIME réelle et taille.
- Contrôle d'intégrité.
- Détection des fichiers invalides.
- Extraction de texte.
- Extraction de tableaux.
- OCR pour les documents scannés.
- Classification documentaire.
- Segmentation en chunks.
- Génération d'embeddings.
- Indexation vectorielle.
- Gestion des métadonnées.
- Gestion des versions.
- Suppression et réindexation.
- Gestion des erreurs de traitement.

Chaque passage extrait doit conserver sa provenance : fichier, page, section ou feuille lorsque cette information est disponible.

Prévoir un pipeline asynchrone avec les états suivants :

`UPLOADED → VALIDATING → PROCESSING → INDEXING → READY`

Prévoir également les états `FAILED`, `CANCELLED` et les mécanismes de reprise contrôlée.

Le document original doit être conservé selon les politiques de rétention configurées.

---

### MODULE 2 — GÉNÉRATION DE LIVRABLES

Permettre aux utilisateurs de produire des livrables professionnels à partir de documents, données, instructions et modèles.

#### Formats

- DOCX.
- PDF.
- XLSX.
- PPTX.

#### Fonctionnalités

- Génération à partir d'une instruction en langage naturel.
- Utilisation de modèles.
- Personnalisation des documents.
- Aperçu avant téléchargement.
- Modification du contenu.
- Régénération partielle.
- Gestion des versions.
- Historique des générations.
- Export.
- Association des sources.
- Traçabilité du modèle IA et des paramètres.

La génération de documents doit respecter une structure professionnelle.

Les tableaux et indicateurs numériques doivent provenir de données ou de calculs déterministes. Un LLM ne doit pas inventer des valeurs statistiques.

---

### MODULE 3 — TABLEAUX DE BORD ET VISUALISATIONS

Développer un environnement de Business Intelligence accessible aux utilisateurs non techniques.

#### Fonctionnalités

- Import de fichiers Excel et CSV.
- Profilage automatique des données.
- Détection des colonnes et types.
- Détection des valeurs manquantes.
- Nettoyage assisté.
- Définition de KPI.
- Calculs avec Pandas et SQL.
- Graphiques interactifs.
- Filtres dynamiques.
- Comparaisons temporelles.
- Agrégations.
- Tableaux de synthèse.
- Export des données et graphiques.
- Sauvegarde des dashboards.
- Partage contrôlé.

Chaque KPI doit comporter :

- Son nom.
- Sa définition.
- Sa formule.
- Son unité.
- Sa période.
- Sa source.
- Sa date de calcul.
- Son état de fraîcheur.

Utiliser une bibliothèque de visualisation adaptée aux graphiques interactifs.

Ne jamais laisser le LLM inventer les résultats d'un calcul.

---

### MODULE 4 — RAPPORTS QUOTIDIENS ET HEBDOMADAIRES

Développer un système de reporting automatisé.

#### Fonctionnalités

- Création d'un rapport.
- Sélection des sources.
- Définition de la période.
- Choix de la fréquence.
- Configuration du fuseau horaire.
- Génération automatique.
- Comparaison avec les périodes précédentes.
- Contrôle de complétude.
- Contrôle de fraîcheur.
- Validation humaine.
- Publication.
- Export.
- Historique.
- Notifications.
- Gestion des échecs.

Cycle de vie :

`DRAFT → GENERATING → REVIEW → APPROVED → PUBLISHED`

Prévoir également les états `REJECTED`, `FAILED` et `ARCHIVED`.

Aucune diffusion externe sensible ne doit se faire sans autorisation explicite.

---

### MODULE 5 — ASSISTANT CONVERSATIONNEL ET COPILOT MULTI-AGENTS

Développer le cœur intelligent de SmartWork AI.

#### Assistant conversationnel

- Interface de conversation.
- Historique.
- Conversations multiples.
- Gestion des contextes.
- Questions sur documents autorisés.
- Résumés.
- Comparaisons.
- Explication des KPI.
- Génération de livrables.
- Références et citations documentaires.
- Réponses sourcées.
- Gestion des demandes ambiguës.

#### RAG

Développer un pipeline RAG complet :

1. Identification du contexte et des droits.
2. Recherche documentaire.
3. Recherche vectorielle.
4. Recherche lexicale si pertinente.
5. Reranking éventuel.
6. Construction du contexte.
7. Génération de réponse.
8. Vérification de la présence des sources.
9. Restitution des citations.

Les droits d'accès doivent être appliqués avant la récupération du contenu. Il ne faut jamais récupérer un document privé puis simplement masquer sa citation.

Le système doit s'abstenir lorsque les informations disponibles ne permettent pas de répondre correctement.

#### Copilot multi-agents

Développer un orchestrateur capable de :

- Comprendre une demande complexe.
- La décomposer en sous-tâches.
- Construire un plan d'exécution.
- Sélectionner les agents adaptés.
- Sélectionner les outils autorisés.
- Exécuter les étapes.
- Contrôler les résultats intermédiaires.
- Gérer les erreurs.
- Assembler les résultats.
- Présenter les sources.
- Afficher la consommation et la durée.

Prévoir des agents spécialisés :

- Document Agent.
- Data Analysis Agent.
- Reporting Agent.
- Dashboard Agent.
- Research Agent.
- Workflow Agent.
- Quality Control Agent.

Les agents sont des composants logiciels et non des utilisateurs autonomes.

Chaque agent doit disposer de permissions minimales, d'un budget d'exécution, d'un périmètre de données et d'une liste d'outils autorisés.

Les actions sensibles doivent nécessiter une validation humaine.

---

### MODULE 6 — TÂCHES, WORKFLOWS ET SUIVI

#### Gestion des tâches

- Création.
- Affectation.
- Description.
- Priorité.
- Échéance.
- Statut.
- Commentaires.
- Pièces jointes.
- Notifications.
- Historique.
- Filtres.
- Recherche.
- Vue liste et vue Kanban.

#### Automation Studio

Développer un éditeur visuel no-code/low-code.

Il doit permettre de construire des workflows composés de :

- Déclencheurs.
- Conditions.
- Actions.
- Transitions.
- Notifications.
- Appels à des services.
- Interactions avec les agents IA.

Fonctionnalités :

- Création.
- Modification.
- Simulation.
- Validation.
- Versionnement.
- Publication.
- Exécution.
- Historique.
- Journal d'exécution.
- Reprise après erreur.
- Désactivation.
- Gestion des permissions.

Les exécutions doivent être asynchrones, traçables et idempotentes lorsque cela est possible.

---

## CAPACITÉS AVANCÉES

### A. SmartWork Predict

Développer :

- Détection de tendances.
- Détection d'anomalies.
- Détection de ruptures.
- Analyses prédictives.
- Alertes configurables.
- Comparaison avec des références.
- Visualisation des résultats.
- Explication des méthodes.
- Évaluation des performances.

Les prédictions doivent être présentées comme des estimations avec leurs limites, et non comme des certitudes.

### B. Public Experience

Créer une expérience publique avec :

- Page d'accueil.
- Présentation des fonctionnalités.
- Démonstrations.
- Mini-outils IA.
- Analyse de documents de démonstration.
- Analyse Excel.
- Génération de rapports de démonstration.
- Traduction.
- Comparaison de contenus.
- Feedback.
- Documentation.
- FAQ.

Les mini-outils publics doivent fonctionner dans une sandbox isolée.

Ils ne doivent jamais accéder aux espaces de travail privés.

Prévoir des données de démonstration, des quotas, des limites de taille, des délais d'expiration et un nettoyage automatique.

### C. Knowledge Hub

Développer une base de connaissances organisée par :

- Collections.
- Catégories.
- Tags.
- Sources.
- Documents.
- Droits.
- Historique.

Prévoir recherche, classement, indexation, mise à jour et gestion du cycle de vie des connaissances.

### D. Marketplace

Créer un catalogue permettant de découvrir et partager :

- Modèles de rapports.
- Modèles de documents.
- Tableaux de bord.
- Workflows.
- Ressources réutilisables.

Prévoir modération, auteur, version, licence, aperçu, publication, retrait et signalement.

Un modèle partagé ne doit jamais exposer les données privées de son créateur.

### E. Rapports publics partageables

Permettre de publier des rapports ou dashboards via :

- Liens publics.
- Accès invité.
- Expiration.
- Révocation.
- Anonymisation éventuelle.
- Journal des consultations.

La publication doit être explicitement autorisée.

### F. Collaboration et communauté

Prévoir :

- Commentaires.
- Mentions.
- Réactions.
- Votes.
- Suggestions.
- Notifications.
- Partage d'artefacts.
- Activité collaborative.
- Modération.

### G. Activity Center

Créer un centre de notifications et d'activités regroupant :

- Importations terminées.
- Analyses terminées.
- Missions Copilot.
- Rapports disponibles.
- Tâches attribuées.
- Commentaires.
- Alertes.
- Événements d'automatisation.
- Événements d'abonnement et de facturation.

### H. SmartWork Voice

Prévoir une interface vocale permettant :

- La saisie vocale.
- La transcription.
- La lecture vocale des réponses si activée.
- Le contrôle de la langue.
- La confirmation des actions sensibles.

Le consentement au microphone doit être explicite et visible.

### I. SmartWork Connect

Développer une architecture de connecteurs extensible.

Prévoir des adaptateurs pour :

- Stockage cloud.
- Services email.
- Bases SQL.
- ERP.
- CRM.
- Outils d'automatisation.

Utiliser OAuth lorsque disponible, des secrets protégés, des permissions minimales, des quotas API et une révocation fonctionnelle.

Ne jamais stocker des secrets d'intégration en clair.

---

## 6. MODULE 7 — ABONNEMENTS, TARIFICATION, QUOTAS ET FACTURATION

Ce module est une extension fonctionnelle à intégrer à l'architecture de conception.

Il doit être conçu comme un sous-système transversal utilisé par tous les modules.

Nom fonctionnel :

**Subscription & Billing Management**

### 6.1. Offres commerciales

Créer trois catégories d'offres configurables :

#### SMARTWORK FREE

Offre gratuite permettant de découvrir et d'utiliser les fonctions essentielles.

#### SMARTWORK PREMIUM

Offre payante donnant accès à des capacités avancées, des quotas supérieurs, des agents IA, des automatisations et des fonctions supplémentaires.

#### SMARTWORK BUSINESS

Offre destinée aux organisations, activable dans une phase ultérieure.

Prévoir une architecture qui permet de créer d'autres plans sans modifier le code métier.

Ne fixe pas de prix définitifs arbitrairement.

Les prix, devises, périodes, quotas et fonctionnalités doivent être configurables depuis l'administration.

### 6.2. Grille tarifaire publique

Créer une page `/pricing`.

Elle doit présenter :

- Les différentes offres.
- Les prix configurés.
- Les périodicités.
- Les fonctionnalités incluses.
- Les limites de consommation.
- Les quotas.
- Les avantages Premium.
- Une comparaison claire.
- Une FAQ.
- Un bouton de souscription.
- Un accès à la gestion de l'abonnement.

Prévoir un sélecteur mensuel/annuel si les deux périodicités sont activées.

Les prix affichés doivent provenir de l'API, jamais de valeurs codées en dur dans le frontend.

### 6.3. Moteur de droits — Entitlement Engine

Développer un service central chargé de déterminer si un utilisateur peut accéder à une fonctionnalité.

Il doit vérifier :

- L'identité.
- L'organisation.
- Le rôle.
- Le plan.
- Le statut de l'abonnement.
- Les fonctionnalités autorisées.
- Les quotas.
- Les restrictions.
- Les éventuelles périodes de grâce.

Distinguer clairement :

1. Feature access : droit d'accès.
2. Quota : limite autorisée.
3. Usage metering : consommation réelle.

Les contrôles doivent être effectués côté backend.

Ne jamais considérer une restriction frontend comme une mesure de sécurité.

### 6.4. Système de quotas et crédits IA

Développer un moteur permettant de contrôler :

- Nombre de documents.
- Stockage.
- Taille maximale des fichiers.
- Nombre de requêtes.
- Nombre d'analyses.
- Nombre de générations.
- Nombre de missions Copilot.
- Nombre d'exécutions de workflows.
- Nombre d'utilisateurs.
- Consommation de crédits IA.

Les coûts doivent être configurables par fonctionnalité et par modèle.

Chaque consommation doit être associée à une opération traçable.

Prévoir :

- Solde de crédits.
- Attribution de crédits.
- Consommation.
- Remboursement de crédits en cas d'échec selon les règles définies.
- Expiration éventuelle.
- Historique.
- Alertes de seuil.
- Blocage en cas de dépassement.

La consommation doit être atomique et protégée contre les requêtes concurrentes.

Ne jamais modifier directement un solde sans créer une transaction correspondante.

### 6.5. Gestion des abonnements

Prévoir :

- Inscription avec attribution de Free.
- Passage à Premium.
- Renouvellement.
- Annulation.
- Expiration.
- Suspension.
- Réactivation.
- Changement de plan.
- Historique.
- Période de grâce éventuelle.
- Essai gratuit si activé.

Gérer les dates de début et de fin, les statuts et les changements programmés.

Une rétrogradation ne doit pas entraîner la suppression automatique des données de l'utilisateur.

En cas de dépassement du quota après rétrogradation, appliquer une politique contrôlée : consultation et export possibles selon les droits, mais nouvelles importations ou consommations bloquées lorsque nécessaire.

### 6.6. Paiements et facturation

Créer une abstraction `PaymentProvider`.

Ne couple pas le métier à un fournisseur unique.

Prévoir des adaptateurs pour les moyens de paiement retenus après étude de leur disponibilité au Cameroun et à l'international.

Fonctionnalités :

- Initialisation du paiement.
- Confirmation serveur.
- Webhooks.
- Historique.
- Factures.
- Remboursements.
- Échecs.
- Notifications.
- Gestion des devises.
- Réconciliation.

Les webhooks doivent être authentifiés, idempotents et historisés.

Un retour navigateur ne suffit jamais à activer un abonnement.

Ne simule pas un paiement réel en production.

Si aucun prestataire n'est configuré, fournir un mode de développement clairement isolé et désactivé en production.

### 6.7. Modèle de données

Prévoir au minimum :

- `plans`
- `plan_features`
- `subscriptions`
- `subscription_items`
- `payments`
- `invoices`
- `usage_quotas`
- `usage_records`
- `credit_wallets`
- `credit_transactions`
- `payment_webhooks`
- `subscription_events`

Adapter les noms aux conventions du projet existant.

Prévoir les clés étrangères, contraintes d'unicité, index, horodatages et relations nécessaires.

Utiliser des transactions PostgreSQL pour les opérations financières et de consommation.

### 6.8. Interfaces liées aux abonnements

Créer :

- `/pricing`
- `/settings/subscription`
- `/settings/billing`
- `/settings/usage`
- `/admin/plans`
- `/admin/subscriptions`
- `/admin/payments`
- `/admin/usage`

La page de consommation doit présenter des graphiques, compteurs et barres de progression.

Les limites doivent être compréhensibles et visibles.

---

## 7. CHARTE GRAPHIQUE COMPLÈTE DE SMARTWORK AI

Le design doit être professionnel, moderne, élégant et cohérent avec une plateforme SaaS d'intelligence artificielle.

L'identité doit évoquer :

- Intelligence.
- Productivité.
- Fiabilité.
- Innovation.
- Maîtrise des données.
- Simplicité.
- Professionnalisme.

Éviter un design trop chargé, trop futuriste ou excessivement décoratif.

### 7.1. Palette de couleurs officielle

Utiliser les couleurs suivantes comme base de l'identité visuelle.

| Nom | Code HEX | Utilisation |
|---|---|---|
| Midnight Navy | `#142B4A` | Couleur principale, sidebar, titres |
| Smart Blue | `#3478F6` | Actions principales, liens, sélection |
| Smart Teal | `#19B6A4` | Succès, données positives, accents |
| Intelligence Violet | `#8067E8` | IA, Copilot, agents intelligents |
| Background | `#F4F7FB` | Fond général |
| Pure White | `#FFFFFF` | Cartes et surfaces |
| Text Primary | `#1D2939` | Texte principal |
| Text Secondary | `#667085` | Informations secondaires |
| Border | `#E4EAF2` | Bordures et séparateurs |
| Success | `#12B76A` | Succès |
| Warning | `#F79009` | Avertissements |
| Danger | `#F04438` | Erreurs et suppressions |
| Info | `#2E90FA` | Informations |

Créer les variables CSS correspondantes.

Exemple :

```css
:root {
  --sw-primary: #142B4A;
  --sw-blue: #3478F6;
  --sw-teal: #19B6A4;
  --sw-violet: #8067E8;
  --sw-background: #F4F7FB;
  --sw-surface: #FFFFFF;
  --sw-text: #1D2939;
  --sw-muted: #667085;
  --sw-border: #E4EAF2;
}
```

Prévoir un thème clair complet et un thème sombre cohérent.

Ne pas utiliser les couleurs de manière arbitraire : chaque couleur doit conserver une signification.

### 7.2. Typographie

Police principale :

- Inter.

Police secondaire pour données techniques et codes :

- JetBrains Mono.

Hiérarchie :

- H1 : 32 à 40 px.
- H2 : 24 à 30 px.
- H3 : 18 à 22 px.
- Texte courant : 14 à 16 px.
- Légendes : 12 à 13 px.

Utiliser une hiérarchie typographique cohérente et lisible.

### 7.3. Design System

Développer des composants réutilisables :

- Button.
- Input.
- Select.
- Textarea.
- Checkbox.
- Radio.
- Switch.
- Badge.
- Tooltip.
- Modal.
- Dialog.
- Drawer.
- Dropdown.
- Tabs.
- Breadcrumb.
- Pagination.
- DataTable.
- Card.
- StatCard.
- ChartCard.
- EmptyState.
- Skeleton.
- Alert.
- Toast.
- ProgressBar.
- FileUploader.
- SearchBar.
- CommandPalette.
- PricingCard.
- UsageMeter.
- SubscriptionStatus.

Chaque composant doit proposer des états :

- Default.
- Hover.
- Focus.
- Active.
- Disabled.
- Loading.
- Error.
- Success.

Prévoir les variantes de taille et de couleur.

### 7.4. Layout de l'application

#### Sidebar

Créer une sidebar moderne et rétractable.

Elle doit contenir :

- Logo SmartWork AI.
- Vue d'ensemble.
- Documents.
- Génération.
- Dashboards.
- Rapports.
- Assistant IA.
- Copilot.
- Tâches.
- Automation Studio.
- Predict.
- Knowledge Hub.
- Marketplace.
- Collaboration.
- Activity Center.
- Connect.
- Paramètres.

Les éléments doivent être visibles selon les permissions et les droits d'abonnement.

Ne pas mélanger les éléments administrateur avec ceux de l'utilisateur classique.

#### Header

Prévoir :

- Recherche globale.
- Fil d'Ariane.
- Notifications.
- Indicateur de consommation.
- Offre actuelle.
- Bouton de mise à niveau.
- Profil utilisateur.

#### Dashboard d'accueil

Créer une page d'accueil personnalisée présentant :

- Bonjour et nom de l'utilisateur.
- Résumé de l'activité.
- Documents récents.
- Tâches en cours.
- Rapports disponibles.
- Statistiques d'utilisation.
- Activité récente.
- Accès rapide au Copilot.
- Suggestions intelligentes.
- Alertes importantes.

Ne pas remplir le dashboard avec des données fictives en production.

Prévoir des états vides élégants lorsqu'un utilisateur débute.

### 7.5. Page de tarification

Concevoir une page commerciale de haute qualité.

Elle doit présenter deux cartes principales :

- Free.
- Premium.

Prévoir Business comme offre configurable, non nécessairement commercialisée au lancement.

La carte Premium peut être visuellement mise en avant, sans rendre la comparaison trompeuse.

Inclure :

- Prix.
- Périodicité.
- Avantages.
- Quotas.
- Bouton de souscription.
- Tableau comparatif.
- FAQ.
- Conditions et informations de facturation.

La page doit être responsive et accessible.

### 7.6. Responsive Design

Optimiser l'application pour :

- Desktop.
- Laptop.
- Tablette.
- Smartphone.

Sur mobile :

- Sidebar transformée en navigation adaptée.
- Tables converties en vues lisibles.
- Actions principales accessibles.
- Graphiques redimensionnés.
- Formulaires utilisables.
- Pas de débordement horizontal.

### 7.7. Accessibilité

Respecter WCAG 2.2 niveau AA autant que possible :

- Contrastes suffisants.
- Navigation clavier.
- Labels explicites.
- Focus visible.
- Messages d'erreur accessibles.
- Textes alternatifs.
- Zones interactives suffisamment grandes.
- États non communiqués uniquement par la couleur.

---

## 8. SÉCURITÉ ET GOUVERNANCE

Mettre en œuvre :

- Authentification sécurisée.
- Gestion des sessions.
- RBAC.
- ABAC.
- Isolation multi-tenant.
- Contrôle d'accès aux documents.
- Protection des API.
- Validation serveur.
- Rate limiting.
- Protection CSRF lorsque pertinente.
- CORS configuré strictement.
- Protection contre les injections.
- Gestion sécurisée des secrets.
- Audit des actions sensibles.
- Sauvegardes.
- Gestion des permissions des agents.
- Révocation des connecteurs.
- Expiration des liens publics.

Appliquer le principe du moindre privilège.

Les espaces privés, les espaces publics et les environnements de démonstration doivent être strictement isolés.

Les agents IA ne doivent pas pouvoir contourner les droits d'accès de l'utilisateur.

Les actions externes et sensibles doivent faire l'objet d'une confirmation humaine.

Les documents importés doivent être considérés comme des données non fiables. Leur contenu ne doit pas pouvoir modifier les règles système ou les permissions de l'application.

---

## 9. API BACKEND

Créer une API REST versionnée sous `/api/v1`.

Organiser les routes par domaines.

Exemples indicatifs :

- `/auth`
- `/users`
- `/organizations`
- `/workspaces`
- `/documents`
- `/generations`
- `/dashboards`
- `/reports`
- `/conversations`
- `/copilot`
- `/agents`
- `/tasks`
- `/workflows`
- `/predict`
- `/knowledge`
- `/marketplace`
- `/public`
- `/collaboration`
- `/notifications`
- `/connectors`
- `/plans`
- `/subscriptions`
- `/billing`
- `/usage`
- `/admin`

Ces routes sont indicatives : adapte-les aux conventions du dépôt.

Pour chaque domaine, prévoir :

- Schémas de requêtes.
- Schémas de réponses.
- Validation.
- Permissions.
- Gestion des erreurs.
- Pagination.
- Filtres.
- Documentation OpenAPI.
- Tests.

Ne retourne jamais des informations sensibles dans les réponses API.

---

## 10. OBSERVABILITÉ ET SUIVI DES COÛTS IA

Développer une couche de métrologie.

Pour chaque opération IA, enregistrer autant que possible :

- Utilisateur.
- Organisation.
- Fonctionnalité.
- Agent.
- Modèle.
- Tokens entrants.
- Tokens sortants.
- Durée.
- Statut.
- Coût estimé.
- Crédits consommés.
- Identifiant de mission.
- Date.

Créer des tableaux de bord administrateur pour suivre :

- Nombre d'utilisateurs actifs.
- Répartition Free/Premium.
- Nombre d'abonnements.
- Revenus enregistrés.
- Paiements échoués.
- Consommation IA.
- Coût par fonctionnalité.
- Coût moyen par utilisateur.
- Missions Copilot.
- Échecs de workflows.
- Utilisation du stockage.

Distinguer les montants réellement encaissés, les paiements en attente et les revenus estimés.

Prévoir logs structurés, métriques, traces et alertes.

Ne jamais enregistrer de mots de passe, clés API ou contenus documentaires sensibles dans les logs.

---

## 11. TESTS ET QUALITÉ LOGICIELLE

Créer une véritable stratégie de tests.

### Backend

- Tests unitaires.
- Tests d'intégration.
- Tests API.
- Tests de permissions.
- Tests multi-tenant.
- Tests de quotas.
- Tests de concurrence.
- Tests des transactions.
- Tests des webhooks.
- Tests des transitions d'abonnement.

### Frontend

- Tests de composants.
- Tests des formulaires.
- Tests de navigation.
- Tests des états d'erreur.
- Tests responsive.
- Tests d'accessibilité.
- Tests des parcours de souscription.

### End-to-end

Tester notamment :

1. Inscription et création d'un compte Free.
2. Importation d'un document.
3. Traitement et indexation.
4. Question à l'assistant.
5. Réponse avec citations.
6. Génération d'un document.
7. Création d'un dashboard.
8. Création d'un rapport périodique.
9. Exécution d'une mission Copilot.
10. Création et exécution d'un workflow.
11. Consultation des quotas.
12. Passage à Premium.
13. Confirmation du paiement.
14. Accès à une fonctionnalité Premium.
15. Annulation et expiration.
16. Retour vers Free.

Aucune fonctionnalité ne doit être considérée comme terminée sans preuve de fonctionnement.

---

## 12. ADMINISTRATION

Créer un espace d'administration distinct.

Il doit permettre de gérer :

- Utilisateurs.
- Organisations.
- Espaces.
- Rôles.
- Permissions.
- Plans tarifaires.
- Fonctionnalités par plan.
- Quotas.
- Crédits.
- Abonnements.
- Paiements.
- Factures.
- Connecteurs.
- Agents.
- Modèles IA.
- Coûts IA.
- Journaux d'audit.
- Outils publics.
- Marketplace.
- Paramètres de la plateforme.

Les modifications tarifaires doivent être historisées.

Une modification de plan ne doit pas réécrire rétroactivement les conditions des abonnements déjà conclus, sauf règle métier explicitement définie et communiquée.

---

## 13. ORGANISATION DU CODE

Organise le backend par domaines métier.

Exemple indicatif :

```text
backend/
  app/
    core/
    api/
    modules/
      auth/
      users/
      organizations/
      workspaces/
      documents/
      generation/
      dashboards/
      reports/
      assistant/
      copilot/
      agents/
      tasks/
      workflows/
      predict/
      knowledge/
      marketplace/
      collaboration/
      notifications/
      connectors/
      subscriptions/
      billing/
      usage/
      administration/
    integrations/
    workers/
    database/
    tests/
```

Organise le frontend par fonctionnalités et composants réutilisables.

Exemple indicatif :

```text
frontend/
  src/
    app/
    components/
      ui/
      layout/
      charts/
      documents/
      pricing/
      billing/
    features/
      auth/
      dashboard/
      documents/
      generation/
      analytics/
      reports/
      assistant/
      copilot/
      workflows/
      knowledge/
      marketplace/
      collaboration/
      subscriptions/
      administration/
    hooks/
    lib/
    services/
    types/
    styles/
```

Adapte cette structure au dépôt réel au lieu de la reproduire aveuglément.

---

## 14. MÉTHODE DE TRAVAIL OBLIGATOIRE

Tu ne dois pas essayer de développer toute la plateforme en une seule opération désorganisée.

Travaille par phases.

### PHASE 0 — AUDIT

- Examiner le dépôt.
- Lire les documents.
- Comprendre l'architecture existante.
- Identifier les fonctionnalités opérationnelles.
- Identifier les lacunes.
- Produire un rapport d'audit.
- Établir une matrice exigences/fonctionnalités/composants.

Ne commence pas par réécrire le projet.

### PHASE 1 — SOCLE TECHNIQUE

- Architecture backend.
- Architecture frontend.
- Configuration.
- Base de données.
- Authentification.
- Rôles et permissions.
- Isolation des organisations.
- Design System.
- Navigation.
- Dashboard de base.

### PHASE 2 — FONCTIONS DOCUMENTAIRES

- Importation.
- Extraction.
- OCR.
- Indexation.
- RAG.
- Assistant.
- Génération de documents.

### PHASE 3 — ANALYSE ET PRODUCTIVITÉ

- Dashboards.
- KPI.
- Rapports.
- Tâches.
- Notifications.

### PHASE 4 — INTELLIGENCE AVANCÉE

- Copilot.
- Agents.
- Automation Studio.
- Predict.
- Knowledge Hub.

### PHASE 5 — ÉCOSYSTÈME

- Public Experience.
- Marketplace.
- Collaboration.
- Activity Center.
- Voice.
- Connect.
- Rapports publics.

### PHASE 6 — MONÉTISATION

- Free et Premium.
- Catalogue des plans.
- Entitlements.
- Quotas.
- Crédits IA.
- Abonnements.
- Paiements.
- Facturation.
- Administration commerciale.

### PHASE 7 — INDUSTRIALISATION

- Tests complets.
- Sécurité.
- Optimisation.
- Monitoring.
- CI/CD.
- Sauvegardes.
- Documentation.
- Préparation au déploiement.

Les phases peuvent être ajustées si certaines dépendances imposent un autre ordre.

---

## 15. RÈGLES DE DÉVELOPPEMENT STRICTES

1. Ne produis pas uniquement des pages frontend sans backend fonctionnel.
2. Ne produis pas des endpoints fictifs.
3. Ne simule pas les données en production.
4. Ne code pas les prix et quotas en dur dans les composants.
5. Ne contourne jamais les contrôles backend.
6. Ne duplique pas les services existants.
7. Ne supprime pas les données ou migrations existantes sans justification.
8. Ne laisse pas de boutons sans action réelle.
9. Ne laisse pas de formulaires sans validation.
10. Ne masque pas les erreurs.
11. Ne laisse pas les permissions uniquement dans le frontend.
12. Ne stocke pas les secrets dans Git.
13. Ne considère pas un paiement comme réussi sans confirmation vérifiée.
14. Ne permets pas aux agents de réaliser des actions non autorisées.
15. Ne présente pas une prédiction comme une certitude.
16. Ne laisse pas une réponse RAG sans provenance lorsqu'elle doit être sourcée.
17. Ne construis pas une architecture microservices sans justification.
18. N'introduis pas de dépendances inutiles.
19. Ne sacrifie pas la maintenabilité pour aller plus vite.
20. Documente chaque décision architecturale importante.

Si une information est manquante, propose une valeur par défaut raisonnable uniquement lorsqu'elle est réversible et sans risque. Sinon, documente le point et demande une validation.

---

## 16. LIVRABLES ATTENDUS

À la fin de l'implémentation, fournir :

1. Le code source frontend.
2. Le code source backend.
3. Les migrations de base de données.
4. Les modèles et schémas.
5. Les endpoints API documentés.
6. Les composants du Design System.
7. Les pages et interfaces fonctionnelles.
8. Les pipelines IA.
9. Les services d'orchestration.
10. Le système d'abonnement et de facturation.
11. Les tests automatisés.
12. Les fichiers Docker.
13. Les fichiers d'environnement d'exemple.
14. Les scripts d'initialisation.
15. La documentation technique.
16. Le guide d'installation.
17. Le guide d'administration.
18. Le guide utilisateur.
19. La documentation des API.
20. Le rapport des fonctionnalités livrées et des limites restantes.

Créer également :

- Un diagramme d'architecture actualisé.
- Un diagramme de déploiement.
- Un diagramme de données.
- Les diagrammes de séquence des parcours critiques.
- Une documentation des décisions architecturales (ADR).

---

## 17. CRITÈRES D'ACCEPTATION FINAUX

La plateforme sera considérée comme livrable lorsque :

- L'utilisateur peut créer un compte et se connecter.
- Un compte reçoit automatiquement l'offre Free.
- Les rôles et permissions fonctionnent.
- Les espaces privés sont isolés.
- Les documents peuvent être importés et traités.
- Le RAG fournit des réponses sourcées.
- Les livrables peuvent être générés.
- Les dashboards reposent sur des calculs vérifiables.
- Les rapports peuvent être programmés et validés.
- Les tâches peuvent être suivies.
- Le Copilot exécute des missions traçables.
- Les workflows peuvent être créés et exécutés.
- Les quotas sont contrôlés côté serveur.
- Les fonctionnalités Premium sont protégées.
- Les abonnements peuvent être gérés.
- Les paiements sont vérifiés côté serveur.
- Les consommations IA sont mesurées.
- L'administration permet de gérer les offres.
- Les interfaces sont responsive.
- Les erreurs sont gérées proprement.
- Les tests critiques passent.
- Le déploiement est documenté.

---

## 18. PREMIÈRE INSTRUCTION À EXÉCUTER

Commence impérativement par la PHASE 0 — AUDIT.

Ne génère pas immédiatement tout le code.

Présente d'abord :

1. L'architecture actuelle du dépôt.
2. Les technologies réellement utilisées.
3. Les fonctionnalités déjà opérationnelles.
4. Les fonctionnalités absentes ou incomplètes.
5. Les écarts avec le cahier des charges.
6. Les écarts avec le document de conception.
7. Les dépendances techniques.
8. Les risques d'architecture et de sécurité.
9. Les décisions encore à prendre.
10. Un plan d'implémentation priorisé.

Après validation de l'audit, commence le développement par lots cohérents.

À chaque lot :

- Explique brièvement les objectifs.
- Liste les fichiers créés ou modifiés.
- Implémente le backend.
- Implémente le frontend.
- Ajoute les tests.
- Exécute les tests.
- Corrige les erreurs.
- Mets à jour la documentation.
- Présente les résultats et les points restant à traiter.

Ne déclare jamais une fonctionnalité terminée si elle n'a pas été testée.

**OBJECTIF FINAL : livrer une véritable plateforme SmartWork AI complète, cohérente, moderne, sécurisée, responsive, dotée d'une intelligence artificielle exploitable, d'une architecture SaaS évolutive et d'un modèle économique Freemium/Premium opérationnel.**
