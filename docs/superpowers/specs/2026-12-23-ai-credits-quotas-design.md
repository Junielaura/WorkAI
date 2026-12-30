# Crédits IA, débit automatique et quotas — Design

Date : 2026-12-23
Statut : validé

## Objectif

Mettre en place un système complet de crédits IA internes adossé au coût réel :

- tarification configurable par fournisseur/modèle, par page OCR et par document traité ;
- conversion en crédits avec `1 crédit = 0,01 €` et minimum 1 crédit par action payante ;
- débit automatique avec pré-autorisation avant appel LLM et règlement au coût réel ;
- quotas bloquants par plan pour les documents, le stockage, les membres, les workflows,
  les tableaux de bord et les rapports ;
- réinitialisation mensuelle de l'allocation du plan, packs de crédits achetables ;
- traçabilité complète dans le grand livre `credit_transactions` et `ai_usage_events`.

Le stockage reste un quota technique séparé, non débité en crédits.

## Tarification

- `CREDIT_EUR_VALUE = 0.01`.
- `credits = 0` si `coût_€ <= 0`, sinon `max(1, ceil(coût_€ / CREDIT_EUR_VALUE))`.
- `AI_MODEL_PRICES` : mapping JSON `"provider:model" -> {"prompt": €/1k, "completion": €/1k}`.
  Repli sur `AI_COST_PER_1K_PROMPT` / `AI_COST_PER_1K_COMPLETION`.
- `OCR_COST_PER_PAGE_EUR = 0.005` et `PROCESSING_COST_PER_DOCUMENT_EUR = 0.01`.
- Les providers gratuits/locaux (extractive, Ollama sans tarif) restent à 0 crédit mais
  restent tracés.

## Données (migration `0017_ai_credits_quotas`)

- `credit_wallets` : `monthly_balance`, `pack_balance`, `period_start`.
  `balance = monthly_balance + pack_balance` reste synchronisé.
- `credit_transactions` : `kind`, `cost_eur`, `balance_after`, `reference`, `meta`.
- `credit_packs` : `code`, `name`, `credits`, `price_eur`, `currency`, `is_active`,
  `sort_order`, `stripe_price_id`.
- `ai_usage_events` : `category`, `quantity`, `unit`, `credits_charged`.
- `plan_features` : nouvelles clés `storage_bytes` et `workflow_runs`.

Packs initiaux : 5 000 crédits / 49 €, 15 000 / 129 €, 50 000 / 399 €.

## Cycle de vie des crédits

- Création wallet : allocation mensuelle initiale du plan (Free 100, Premium 5 000,
  Business personnalisé).
- Réinitialisation mensuelle au changement de mois : `monthly_balance` remis à
  l'allocation du plan (sauf Business `None`), `pack_balance` conservé.
- Changement de plan : `monthly_balance` ajusté immédiatement à l'allocation du nouveau
  plan (sans transaction supplémentaire pour préserver le ledger de consommation).
- LLM : estimation conservatrice (tokens prompt estimés + `max_tokens`), réservation
  `llm_reserve`, puis règlement au coût réel (`llm_settle`) avec remboursement du surplus
  ou complément plafonné au solde ; libération complète en cas d'échec du provider.
- Consommation : `monthly_balance` d'abord, puis `pack_balance`.
- Crédits insuffisants : `QuotaExceededError` (HTTP 400, code `quota_exceeded`).
- OCR : pages OCR distinctes facturées dans `process_version`.
- Traitement documentaire : forfait par version traitée.

## Quotas

| Feature | Free | Premium | Business |
|---|---|---|---|
| documents | 50 | illimité | illimité |
| dashboards | 3 | illimité | illimité |
| reports | 5 | illimité | illimité |
| members | 5 | 20 | illimité |
| workflow_runs / mois | 20 | 500 | illimité |
| storage_bytes | 100 Mo | 5 Go | 50 Go |
| ai_credits | 100 | 5 000 | personnalisés (`None`) |

Contrôles bloquants avant création : documents, stockage (taille du fichier + versions
existantes documents/livrables), membres, exécutions de workflow du mois, dashboards,
rapports et crédits. Les plans existants reçoivent les nouvelles features manquantes via
`ensure_default_plans`.

## API

- `GET /api/v1/billing/credits/packs` : catalogue public des packs.
- `POST /api/v1/billing/credits/packs/{code}/purchase` : achat via `PaymentProvider`.
- `GET /api/v1/billing/usage` : crédits enrichis (`monthly_balance`, `pack_balance`,
  `period_start`) et quotas détaillés.
- `GET /api/v1/billing/credits/transactions` : champs du grand livre.
- Achat : MockProvider crédite immédiatement ; Stripe crée une session Checkout
  `mode=payment` et le crédit est idempotent (contrainte unique sur la référence).

## Frontend

`frontend/app/(dashboard)/settings/page.tsx` affiche solde mensuel, packs, période,
quotas et historique ; achat de packs via l'API.

## Tests

- Conversion coût → crédits (arrondi, minimum 1, gratuit = 0).
- Débit LLM (réservation, règlement, remboursement, échec).
- OCR et traitement documentaire.
- Quotas documents/stockage/membres/workflows/dashboards/rapports/crédits.
- Réinitialisation mensuelle, changement de plan, packs et idempotence.
- Non-régression de `backend/tests/test_billing.py`.
