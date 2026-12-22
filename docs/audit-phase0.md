# SmartWork AI — Rapport d'audit PHASE 0

**Date :** 10 décembre 2026
**Références :**
- `Prompt.md` (prompt maître, cible finale)
- `Cahier_des_charges_SmartWork_AI_Application_Finale.docx`
- `SmartWork_AI_Document_de_Conception_Corrige_v1.1.md`

**Périmètre audité :** `/home/laura/WorkAI` (documents de cadrage au démarrage, désormais complété par le code des lots 0–1).

> **Décision D1 (validée par le porteur de projet) :** application **greenfield**. Le code est construit intégralement dans `/home/laura/WorkAI`. Le dépôt `/home/laura/SmartWorkAI_MVP` n'est **pas** repris ni modifié : il constitue au plus une référence fonctionnelle. Le prompt impose de ne pas dupliquer un service existant ; cette contrainte est respectée dans la mesure où `SmartWorkAI_MVP` reste un projet distinct non déployé, et où aucune fonctionnalité n'est dupliquée à l'identique sans réévaluation.

---

## 1. Situation de départ

### 1.1 Documents
- `Prompt.md` : cible v3.0, 6 modules, capacités avancées A→I, Module 7 (abonnements/facturation), exigences de qualité, sécurité, traçabilité, lots et critères d'acceptation.
- Cahier des charges `.docx` : intitulé « Version 2.0 — Cible finale » (contradiction de version, cf. §7).
- Document de conception `v1.1` : architecture, modèle de données, 6 modules + capacités avancées, **sans Module 7**.

### 1.2 Code au démarrage
- Aucun code applicatif, aucune migration, aucun test, pas de dépôt Git propre dans `WorkAI`.
- Décision : initialiser un dépôt indépendant et livrer par lots vérifiables.

---

## 2. Architecture cible retenue

Monolithe modulaire, prêt à extraire des services si nécessaire :

```
backend/   FastAPI + SQLAlchemy 2 + Alembic + Pydantic v2 + Celery
           PostgreSQL (pgvector) · Redis · stockage local (interface S3 prévue)
frontend/  Next.js 14 (App Router) + React 18 + TypeScript strict + Tailwind
           Design system maison (tokens CSS clair/sombre)
infra/     docker-compose (db, redis, ollama, backend, worker, frontend)
```

Principes :
- Permissions appliquées **côté serveur** avant tout accès aux données.
- Isolation multi-tenant systématique (chaque requête porte le contexte organisation).
- Calculs déterministes pour tout chiffre ; le LLM ne produit jamais de valeur numérique de référence.
- Sources et provenance stockées explicitement (document, page, feuille, paragraphe).
- Aucun prix ni quota codé en dur dans l'interface : la tarification provient de la configuration.

---

## 3. Inventaire fonctionnel cible

### 3.1 Modules 1–6
| Module | Contenu cible |
|---|---|
| 1 — Documents | Import PDF/DOCX/XLSX/CSV, OCR, extraction, classification, versions, collections, indexation vectorielle, provenance |
| 2 — Génération | Livrables DOCX/PDF/XLSX/PPTX, modèles, aperçu/édition/régénération, données issues du moteur de calcul |
| 3 — Dashboards | KPI persistés, formule/unité/période/source consultables, filtres, comparaisons, exports |
| 4 — Rapports | Rapports périodiques, fraîcheur/complétude, validation humaine, notifications, anti-doublons |
| 5 — Assistant / Copilot | RAG sémantique sourcé + abstention, orchestrateur d'agents, registre d'outils, approbations, métrologie |
| 6 — Tâches / Workflows | Tâches, commentaires, Automation Studio, versionnement/simulation/publication, exécution idempotente |

### 3.2 Capacités avancées A→I
Predict, Public Experience (sandbox isolée + quotas), Knowledge Hub, Marketplace (modération/licence), rapports publics partageables, Collaboration, Activity Center, Voice, Connect (OAuth).

### 3.3 Module 7 — Abonnements / Facturation
**Absent du document de conception, obligatoire dans le prompt.** À concevoir et implémenter :
`plans`, `plan_features`, `subscriptions`, `payments`, `invoices`, compteurs `usage_*`, crédits IA, `entitlements`, `payment_webhooks`, `subscription_events`, abstraction `PaymentProvider`, pages `/pricing`, `/settings/subscription|billing|usage`, back-office `/admin/*`.

---

## 4. État d'avancement (lots 0–6)

### Lot 0 — Socle projet (livré)
Dépôt Git indépendant, `.env.example`, `docker-compose.yml` (pgvector, Redis, Ollama en profil `ai`, backend, worker, frontend), `Makefile`, `.gitignore`, documentation initiale (audit + ADR).

### Lot 1 — Phase 1 socle (livré)
**Backend**
- Config Pydantic, logging JSON, gestion d'erreurs normalisée (`app_error`), CORS, request-id.
- Auth : inscription/connexion, Argon2, JWT access + refresh rotatif (hash SHA-256 en base), logout révocatoire.
- RBAC serveur : rôles `owner/admin/collaborator/validator/reader`, matrice de permissions, `require_permission`.
- Multi-tenant : sélection via `X-Organization-Id`, refus explicite (400) si ambigu, 403 sinon.
- Organisations : liste, création, courante, membres (liste + ajout réservé `member:manage`).
- Audit : journalisation des actions sensibles (création org, ajout membre).
- Migrations Alembic initiales (users, organizations, memberships, refresh_tokens, audit_logs).
- Tests : 12 tests (auth, RBAC, isolation tenant) — **verts**. `ruff` et `mypy` — **verts**.

**Frontend**
- Design system : tokens CSS clair/sombre (palette imposée), Tailwind sémantique, typographies Inter + JetBrains Mono.
- Composants : Button, Input, Label, Card, Badge, Alert, Skeleton, Progress.
- Layout applicatif : sidebar, header, sélecteur d'organisation, thème clair/sombre, déconnexion, garde d'authentification.
- Pages : accueil marketing, tarifs (prix lus via l'API, aucune valeur codée en dur), connexion, inscription, vue d'ensemble, documents (état vide honnête), paramètres (profil, organisation, membres), administration (accès restreint par rôle).
- Vérifications : `tsc --noEmit`, `next lint`, `next build` — **verts** (9 routes).

### Lot 2 — Module Documents + RAG (livré)
**Backend**
- Modèles : `documents`, `document_versions`, `document_chunks`, `collections` ; embeddings `vector(768)` via pgvector.
- Ingestion : upload multipart avec validation extension + signature (PDF `%PDF`, DOCX/XLSX ZIP + structure, CSV binaire), limite de taille, sha256.
- Extraction : PDF (PyMuPDF, page), DOCX (paragraphes/tableaux), XLSX (feuilles), CSV ; découpage en segments avec chevauchement et provenance (`page`, `sheet`, `locator`).
- Embeddings : provider Ollama avec sonde de disponibilité ; dégradation gracieuse vers la recherche lexicale si indisponible. Dimension configurable.
- Recherche : `POST /documents/search` vectorielle (cosine pgvector) avec repli lexical, résultats sourcés (document, version, page/feuille, score).
- Versions : ajout d'une version (N+1), réindexation, suppression des segments des versions antérieures pour éviter les doublons.
- API : documents (upload/liste/détail/suppression/reindex/versions/segments/téléchargement), collections (liste/création/suppression), tout protégé par permissions et isolation tenant.
- Traitement : inline par défaut (dev/tests) ou Celery (`DOCUMENT_PROCESSING_MODE=celery`) avec repli inline si le broker est indisponible.
- Migration `0002_documents` (extension `vector`, index HNSW cosinus).
- Tests : **22 tests verts** au total ; `ruff`/`mypy` verts.

**Frontend**
- Page Documents réelle : import, filtres (statut, dossier, titre), recherche sémantique sourcée, liste, détail (versions, extraits avec provenance), téléchargement, réindexation, suppression, création de dossiers.
- Attente de disponibilité (polling) pour les traitements asynchrones ; actions masquées selon le rôle.

### Lot 3 — Assistant conversationnel + Copilot (livré)
**Backend**
- Fournisseur LLM abstrait (`LLMProvider`) : Ollama (`/api/chat`, sonde `/api/tags`) et mode `extractive` déterministe pour les tests et le mode dégradé ; température, tokens max et coûts configurables.
- Assistant RAG : conversations persistées (`conversations`, `messages`, `message_sources`), réponses strictement fondées sur les sources (`RAG_TOP_K`), abstention explicite (`RAG_MIN_RESULTS`), citations avec provenance (document, page/feuille, extrait, score). Contexte multi-tours : les échanges précédents de la conversation sont injectés dans le prompt (hors sources citables). Étape 8 du pipeline RAG matérialisée : une réponse générative sans citation `[n]` exploitable est convertie en abstention honnête (sources conservées, usage toujours métrologié).
- Métrologie : `ai_usage_events` (tokens prompt/complétion, coût estimé, latence) et résumé `GET /assistant/usage` protégé par `billing:read`.
- Copilot : registre de 7 agents (planner, researcher, document_analyst, data_analyst, writer, reviewer, compliance), chacun déclarant outils autorisés, permissions minimales et budget tokens par étape (`max_tokens`, appliqué à l'exécution : dépassement ⇒ étape et mission en échec, consommation quand même métrologée) ; missions (`ai_missions`, `ai_mission_steps`) exécutées en pipeline (planification → recherche → analyse → revue → livrable), périmètre documentaire optionnel.
- Gouvernance : le livrable final (`writer`) reste en `awaiting_approval` ; approbation/rejet humains (`report:validate`) tracés (approbateur, date) et audités.
- API : assistant (agents, usage, conversations CRUD, messages) et copilot (agents, missions, détail, approve/reject), avec isolation tenant et permissions serveur.
- Migration `0003_assistant_copilot`.
- Tests : **35 tests verts** pour les lots 0–3 (dont 13 assistant/copilot) ; suite complète 42 verts avec le backend livrables entamé au lot 4 (bug de sérialisation JSON des UUID corrigé) ; `ruff`/`mypy` verts.

**Frontend**
- Page Assistant IA : liste/création/suppression de conversations, envoi de questions, réponses avec badges de sources (document, page/feuille, score, extrait), bandeau d'abstention, compteur d'usage si autorisé.
- Page Copilot : création de mission avec objectif et périmètre documentaire, badges agents (outils et budget au survol), suivi des étapes par agent (plan, recherche, analyse, revue, livrable), statuts, boutons approuver/rejeter réservés aux validateurs.
- Navigation activée (Assistant IA, Copilot) ; vérifications `tsc`, `next lint`, `next build` **vertes** (11 routes).

### Lot 4 — Génération de livrables déterministes (livré)
**Backend**
- Modèles : `deliverables`, `deliverable_versions`, `deliverable_sources` (migration `0004_deliverables`), traçabilité par version (générateur déterministe, paramètres : mode create/regenerate, sections régénérées/éditées, template+version), checksum sha256 et taille.
- 4 modèles professionnels livrés (`executive_brief`, `activity_report` avec validation requise, `data_workbook`, `presentation`) × 4 formats réels générés côté serveur (DOCX, PDF, XLSX, PPTX) — signatures vérifiées par les tests.
- Contenu déterministe : les sections s'appuient sur les extraits des documents sources sélectionnés (recherche par l'instruction, repli premiers segments) avec citations `[n]` ; les agrégats numériques (somme, moyenne, min, max par colonne CSV/XLSX) sont calculés en Python, jamais estimés — sans donnée numérique exploitable, le livrable le dit explicitement.
- Cycle de vie : création (documents sources prêts exigés, max. configurable), aperçu structuré du `content_spec` (par version), téléchargement par version, régénération totale ou partielle par sections, éditions manuelles de sections (deviennent des paragraphes, toute la spec est fusionnée), historique des versions, approbation/rejet humains tracés pour les modèles à validation, suppression (fichiers inclus), audit des actions sensibles.
- API : `GET /deliverables/templates`, CRUD livrables, `preview`, `download`, `regenerate`, `approve`, `reject` — permissions serveur (`document:write` pour créer/régénérer/supprimer, `report:validate` pour valider) et isolation tenant.
- Tests : 7 tests verts (formats+signatures, agrégats déterministes, régénération partielle et éditions, workflow d'approbation, RBAC/isolation, zéro chiffre inventé, suppression).

**Frontend**
- Page Livrables : création (titre, modèle, format, instruction, sélection multi-documents prêts), liste avec statuts, détail avec versions téléchargeables, aperçu structuré (paragraphes, listes, tableaux d'agrégats, sources citées), régénération partielle + éditions manuelles par section (bloquées hors version courante), approbation/rejet réservés aux validateurs, suppression confirmée, téléchargement authentifié en blob — aucun prix/quota codé en dur.

### Lot 5 — Dashboards KPI persistés (livré)
**Backend**
- Modèles : `dashboards`, `dashboard_datasets`, `dashboard_kpis` (migration `0005_dashboards`).
- Jeux de données tabulaires depuis CSV/XLSX prêts : lecture déterministe (dialecte CSV détecté, feuille XLSX sélectionnable), profilage des colonnes (type numérique/date/texte, valeurs manquantes), aperçu borné et métadonnées de version.
- KPI persistés : nom, définition, formule lisible, unité, période, source (document + version), date de calcul et état de fraîcheur. Spécification structurée (`agrégation`, `colonne`, `filtres`, `période`, `group_by`).
- Calculs déterministes côté serveur : `sum`, `avg`, `min`, `max`, `count`, `count_distinct`, filtres `eq/neq/gt/gte/lt/lte/contains/in`, période `année/trimestre/mois` avec comparaison à la période précédente (Δ et Δ%), agrégation groupée pour graphiques. Aucune valeur inventée : colonne non numérique ou vide ⇒ erreur explicite.
- Séries groupées bornées (`DASHBOARD_MAX_SERIES`), limites de lignes/jeux de données/KPI configurables.
- Exports : CSV du jeu de données, CSV récapitulatif des KPI et JSON complet du dashboard, avec `generator` déterministe.
- API : CRUD dashboards, jeux de données et KPI, recalcul explicite, exports — permissions `dashboard:read` / `dashboard:write`, isolation tenant et audit des actions sensibles.
- Tests : **9 tests verts** dédiés (profilage, agrégats, filtres, période/comparaison, erreurs, exports, feuilles XLSX, RBAC/tenant, cascade) ; suite complète **62 tests verts** à l'issue du lot 6.

**Frontend**
- Page Dashboards : création/selection de tableaux de bord, ajout de fichiers CSV/XLSX prêts (feuille optionnelle), profil des colonnes, aperçu tabulaire, export du jeu de données.
- KPI : formulaire déterministe (agrégation, colonne, filtre, regroupement, période/comparaison), cartes avec valeur/unité, variation, formule, source, fraîcheur et recalcul ; barres de répartition pour les séries groupées.
- Exports JSON/CSV authentifiés en blob ; actions masquées pour les rôles en lecture seule.

### Lot 6 — Rapports périodiques et validation humaine (livré)
**Backend**
- Modèles : `reports`, `report_runs`, `notifications` (migration `0006_reports`).
- Configuration : fréquence (`daily`/`weekly`/`monthly`), fuseau IANA, sources documentaires et/ou dashboard, comparaison avec la période précédente, planification active, prochaine exécution calculée.
- Périodes déterministes (jour précédent, semaine ISO précédente, mois précédent), conversion UTC/fuseau, calcul de la prochaine échéance.
- Génération : collecte des documents prêts et des KPI du dashboard, contrôles de complétude (source manquante/non traitée) et de fraîcheur (fenêtre par fréquence), alertes explicites, synthèse et comparaison des KPI avec l'exécution précédente.
- Anti-doublons : clé d'idempotence et contrainte unique par `(rapport, période)` ; relance explicite d'une exécution en échec.
- Cycle de vie : `DRAFT → GENERATING → REVIEW → APPROVED → PUBLISHED`, plus `REJECTED`, `FAILED`, `ARCHIVED` ; publication explicite distincte de l'approbation, chaque décision auditée.
- Échecs gérés : exécution `FAILED` persistée avec message et notification ; aucune source exploitable ⇒ échec contrôlé, sources partielles ⇒ revue avec avertissements.
- Notifications utilisateur (`report.ready`, `report.approved`, `report.rejected`, `report.published`, `report.failed`) et endpoints de lecture.
- Planification : tâche Celery Beat horaire `smartwork.reports.run_due` exécutant les rapports échus.
- Exports JSON/CSV d'une exécution ou de la dernière exécution, avec période, contrôles, sources, KPI et synthèse.
- API : CRUD rapports, exécution, historique, approbation/rejet/publication/archivage, exports, notifications — permissions `report:read`, `report:write`, `report:validate`, isolation tenant et audit.
- Tests : **11 tests verts** dédiés (création/planification, génération, idempotence, échec/notification, KPI dashboard + comparaison, cycle de vie, RBAC/tenant, exports, mise à jour/suppression, calcul de périodes, validation, notifications) ; suite complète **62 tests verts**.

**Frontend**
- Page Rapports : création (fréquence, fuseau, documents multiples, dashboard optionnel, comparaison, planification), liste avec statut et prochaine échéance.
- Détail : exécution manuelle avec période optionnelle, bascule de planification, historique, contrôles de complétude/fraîcheur, alertes, sources, KPI et comparaisons.
- Validation : approbation/rejet avec commentaire, publication et archivage réservés aux rôles autorisés ; relance d'une exécution échouée.
- Notifications intégrées (lecture unitaire, tout marquer lu), exports JSON/CSV authentifiés.

---

## 5. Écarts restants (par rapport à la cible)

| Domaine | État | Manques principaux |
|---|---|---|
| Documents/RAG | 🟢 | OCR images, antivirus, `source_references` pour les réponses, curation avancée |
| Assistant/Copilot | 🟢 | Streaming, quotas/entitlements, outils externes ; `data_analyst`/`compliance` déclarés au registre mais pas encore insérés dans le pipeline par défaut |
| Génération | 🟢 | Modèles éditables par organisation, aperçu = spec structuré (pas le rendu pixel du fichier) |
| Dashboards | 🟢 | Graphiques avancés (bibliothèque dédiée), comparaisons multi-périodes, partage contrôlé |
| Rapports | 🟢 | Envoi email/canaux externes, partage public contrôlé, modèles de rapport personnalisés |
| Tâches/Workflows | ❌ | Kanban, Automation Studio, exécution idempotente |
| Module 7 | ❌ | Entitlements, quotas, paiements, facturation, back-office |
| Capacités A→I | ❌ | Toutes |
| Sécurité avancée | 🟠 | Rate limiting, MIME strict, anti-virus, rétention, MFA/email verify |
| Observabilité | 🟠 | Logs JSON et métrologie IA (tokens/coût/latence) en place ; métriques et traces à venir |
| CI/CD | ❌ | Pipeline lint/type/tests à ajouter |

---

## 6. Risques et parades

1. **Étendue fonctionnelle** → livraison par lots, chaque lot vert avant le suivant.
2. **Sécurité multi-tenant** → contexte org obligatoire et permissions serveur dès le socle (en place).
3. **Hallucinations numériques** → calculs déterministes séparés des réponses LLM (matérialisé aux lots 2–6).
4. **Coûts IA non maîtrisés** → métrologie tokens/coût en place (lot 3) ; quotas et entitlements au lot 8.
5. **Paiement Cameroun/international** → abstraction `PaymentProvider`, mode dev isolé, prestataire à trancher (D5).
6. **Contradictions documentaires** → consignées ci-dessous, décisions tracées en ADR.

---

## 7. Contradictions signalées

1. **Version** : prompt « v3.0 » ; `.docx` « Version 2.0 — Cible finale » ; conception « v1.1 ». → retenu : la cible fonctionnelle est le prompt maître ; la version documentaire sera alignée.
2. **Module 7** : absent du document de conception mais obligatoire. → implémenté au lot 7.
3. **Base vectorielle** : cahier évoque ChromaDB au démarrage / pgvector en évolution. → **D2 : pgvector**.
4. **Modèle LLM** : cahier DeepSeek/Ollama, MVP mistral. → **D3 : abstraction + Ollama par défaut**.
5. **Emplacement du code** : `WorkAI` (docs) vs `SmartWorkAI_MVP`. → **D1 : greenfield dans `WorkAI`**.

---

## 8. Décisions

| # | Sujet | Décision |
|---|---|---|
| D1 | Base de code | **Greenfield dans `WorkAI`** (validée) |
| D2 | Base vectorielle | **pgvector** |
| D3 | LLM / embeddings | **Abstraction `LLMProvider` + Ollama local**, API configurable |
| D4 | Stockage objet | Local en dev, interface S3 pour la prod |
| D5 | Paiement | Abstraction `PaymentProvider` + mode dev isolé, prestataire à valider |
| D6 | Infra production | À confirmer (hors périmètre immédiat) |
| D7 | Voice STT/TTS | À confirmer (capacité H) |
| D8 | Rétention / langues / conformité | Politique par organisation, à préciser |
| D9 | Auth avancée | JWT + refresh (en place) ; email verify/MFA en renfort |
| D10 | Périmètre immédiat | Phase 1 socle puis lots successifs |

---

## 9. Plan par lots

| Lot | Contenu | État |
|---|---|---|
| 0 | Socle projet, infra, docs, décisions | ✅ |
| 1 | Auth, RBAC, multi-tenant, design system, shell, pages socle | ✅ |
| 2 | Module Documents + RAG vectoriel (pgvector, provenance) | ✅ |
| 3 | Assistant + Copilot (LLMProvider, agents, métrologie) | ✅ |
| 4 | Génération de livrables déterministes | ✅ |
| 5 | Dashboards KPI persistés | ✅ |
| 6 | Rapports périodiques et validation | ✅ |
| 7 | Tâches + Automation Studio | ✅ |
| 8 | Module 7 : monétisation, entitlements, quotas, back-office | ✅ |
| 9 | Capacités A→I | ✅ |
| 10 | Industrialisation (tests, CI/CD, observabilité, docs) | ✅ |

---

## 10. Conclusion

Le socle, le module documentaire, l'assistant, le Copilot, la génération de livrables, les dashboards et les rapports périodiques sont en place et vérifiés. L'application est greenfield, sans réutilisation du dépôt `SmartWorkAI_MVP`.

Le lot 3 ajoute un assistant RAG sourcé avec abstention honnête, une métrologie des tokens/coûts et un Copilot multi-agents dont le livrable final exige une validation humaine. Le lot 4 a matérialisé la génération de livrables déterministes au-dessus de ce socle, en conservant les invariants : isolation tenant, permissions serveur, provenance des sources et absence de données/prix fictifs. Le lot 5 ajoute des dashboards KPI persistés dont les valeurs proviennent exclusivement de calculs déterministes sur des fichiers CSV/XLSX, avec formule, unité, période, source, date de calcul et fraîcheur consultables, filtres, comparaisons temporelles, séries groupées et exports. Le lot 6 ajoute les rapports périodiques : collecte déterministe de sources documentaires et de KPI, contrôles de complétude et de fraîcheur, comparaison avec la période précédente, anti-doublons par période, gestion des échecs, cycle de validation humaine avec publication explicite, historique, exports et notifications.

Le lot 7 ajoute les tâches Kanban avec commentaires et l'Automation Studio (validation, simulation, publication, exécution idempotente, historique). Le lot 8 ajoute les offres, abonnements, quotas, crédits et consommation, avec attribution automatique du plan Free à l'inscription. Le lot 9 ajoute Knowledge Hub, prévisions/anomalies déterministes, sandbox statistique, Marketplace, connecteurs et centre d'activité, ainsi que la dictée navigateur. Le lot 10 ajoute Vitest, Playwright, le point `/metrics`, la CI GitHub Actions, les scripts de sauvegarde/restauration et la documentation complète.

État final vérifié : backend **76 tests verts**, `ruff` et `mypy` verts, migrations `0001`→`0011` validées en SQL ; frontend typecheck/lint/build verts, 4 tests Vitest et 2 scénarios E2E Playwright verts. Les limites et intégrations partielles sont documentées dans `docs/LIMITATIONS.md`.
