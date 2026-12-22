# Documentation API

Documentation interactive : `http://localhost:8000/docs` (Swagger UI) et
`http://localhost:8000/redoc`. Schéma OpenAPI : `GET /openapi.json`.

## Authentification

1. `POST /api/v1/auth/register` crée un compte, une organisation, un abonnement Free et des jetons.
2. `POST /api/v1/auth/login` retourne `access_token` et `refresh_token`.
3. Envoyez `Authorization: Bearer <access_token>` sur les routes protégées.
4. Ajoutez `X-Organization-Id: <uuid>` si l'utilisateur appartient à plusieurs organisations.
5. `POST /api/v1/auth/refresh` renouvelle la paire de jetons ; `POST /api/v1/auth/logout` révoque
   le refresh token.

```bash
curl -X POST http://localhost:8000/api/v1/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"email":"vous@example.com","password":"mot-de-passe"}'
```

## Conventions

- Base : `/api/v1`.
- Erreurs : `{"error":{"code":"...","message":"...","details":{...}}}`.
- Pagination : `limit` / `offset` lorsque pertinent ; les listes renvoient `items` et `total`.
- Les dates sont en ISO 8601 UTC.
- Les permissions sont vérifiées par rôle côté serveur.

## Endpoints principaux

### Santé et métriques

| Méthode | Chemin | Description |
| --- | --- | --- |
| GET | `/health` | Sonde de vie. |
| GET | `/metrics` | Métriques Prometheus. |

### Authentification et utilisateurs

| Méthode | Chemin | Description |
| --- | --- | --- |
| POST | `/auth/register` | Inscription + organisation + offre Free. |
| POST | `/auth/login` | Connexion. |
| POST | `/auth/refresh` | Rotation des jetons. |
| POST | `/auth/logout` | Révocation du refresh token. |
| GET | `/users/me` | Profil et appartenances. |
| PATCH | `/users/me` | Mettre à jour le nom complet et l'adresse e-mail. |

### Organisations

| Méthode | Chemin | Description |
| --- | --- | --- |
| GET | `/organizations/current` | Organisation active. |
| GET | `/organizations/current/members` | Membres et rôles. |
| POST | `/organizations/current/members` | Ajouter un utilisateur existant. |

### Documents

| Méthode | Chemin | Description |
| --- | --- | --- |
| GET/POST | `/documents` | Lister / importer un document. |
| GET/DELETE | `/documents/{id}` | Détail / suppression. |
| POST | `/documents/{id}/versions` | Ajouter une version. |
| POST | `/documents/{id}/reindex` | Réindexer. |
| POST | `/documents/{id}/cancel` | Annuler un traitement. |
| POST | `/documents/{id}/retry` | Relancer après échec/annulation. |
| PATCH | `/documents/{id}/classification` | Corriger le type. |
| GET | `/documents/{id}/chunks` | Extraits et provenance. |
| GET | `/documents/{id}/download` | Fichier original. |
| POST | `/documents/search` | Recherche sourcée. |
| GET/POST | `/collections` | Dossiers. |

### Assistant, Copilot, livrables

| Méthode | Chemin | Description |
| --- | --- | --- |
| GET/POST | `/assistant/conversations` | Conversations. |
| POST | `/assistant/conversations/{id}/messages` | Poser une question. |
| GET | `/assistant/usage` | Consommation IA. |
| POST | `/copilot/missions` | Lancer une mission. |
| GET | `/copilot/missions/{id}` | Suivre une mission. |
| GET/POST | `/deliverables` | Livrables et génération. |

### Dashboards et rapports

| Méthode | Chemin | Description |
| --- | --- | --- |
| GET/POST | `/dashboards` | Tableaux de bord. |
| POST | `/dashboards/{id}/datasets` | Ajouter un dataset. |
| POST | `/dashboards/{id}/kpis` | Ajouter un KPI. |
| POST | `/dashboards/{id}/kpis/{kpi_id}/compute` | Recalculer. |
| GET | `/dashboards/{id}/export` | Export JSON/CSV. |
| GET/POST | `/reports` | Rapports périodiques. |
| POST | `/reports/{id}/run` | Générer une exécution. |
| POST | `/reports/{id}/runs/{run_id}/approve` | Approuver. |
| POST | `/reports/{id}/runs/{run_id}/publish` | Publier. |
| GET | `/reports/{id}/runs/{run_id}/export?format=json|csv|docx|pdf|xlsx` | Export. |

### Tâches et workflows

| Méthode | Chemin | Description |
| --- | --- | --- |
| GET/POST | `/tasks` | Tâches (filtres `status`, `assignee_id`, `q`). |
| PATCH/DELETE | `/tasks/{id}` | Modifier / supprimer. |
| GET/POST | `/tasks/{id}/comments` | Commentaires. |
| GET/POST | `/workflows` | Workflows. |
| PATCH/DELETE | `/workflows/{id}` | Modifier un brouillon / supprimer. |
| POST | `/workflows/{id}/validate` | Valider. |
| POST | `/workflows/{id}/simulate` | Simuler. |
| POST | `/workflows/{id}/publish` | Publier. |
| POST | `/workflows/{id}/run` | Exécuter (idempotence optionnelle). |
| GET | `/workflows/{id}/runs` | Historique. |

### Facturation

| Méthode | Chemin | Description |
| --- | --- | --- |
| GET | `/plans/public` | Offres publiques (sans auth). |
| GET | `/billing/subscription` | Abonnement courant. |
| GET | `/billing/usage` | Quotas et consommation. |
| POST | `/billing/change-plan` | Changer d'offre (`billing:manage`). |
| POST | `/billing/credits/consume` | Débiter des crédits. |
| GET | `/billing/credits/transactions` | Historique des crédits. |
| GET | `/billing/payment-provider` | Récupérer le fournisseur de paiement actif. |

### Capacités

| Méthode | Chemin | Description |
| --- | --- | --- |
| POST | `/capabilities/predict` | Prévision + anomalies. |
| POST | `/capabilities/sandbox` | Statistiques (auth). |
| POST | `/capabilities/sandbox/public` | Statistiques publiques bornées (sans auth). |
| GET/POST | `/knowledge` | Articles Knowledge Hub. |
| PATCH/DELETE | `/knowledge/{id}` | Modifier / supprimer. |
| GET | `/marketplace` | Catalogue de modèles. |
| POST | `/marketplace/{id}/install` | Installer un modèle. |
| GET/POST | `/connectors` | Connecteurs. |
| PATCH/DELETE | `/connectors/{id}` | Modifier / supprimer. |
| GET | `/activity` | Journal d'audit. |

### CV

| Méthode | Chemin | Description |
| --- | --- | --- |
| GET | `/cv/templates` | Modèles disponibles. |
| GET/POST | `/cv/resumes` | Lister / créer un CV privé. |
| GET/PATCH/DELETE | `/cv/resumes/{id}` | Lire / modifier / supprimer. |
| POST | `/cv/resumes/{id}/duplicate` | Dupliquer. |
| POST/DELETE/GET | `/cv/resumes/{id}/photo` | Photo (JPEG/PNG/WebP, 2 Mo max). |
| GET | `/cv/resumes/{id}/export?format=pdf|docx` | Exporter en PDF ou DOCX. |
| POST | `/cv/import` | Importer un PDF/DOCX (multipart `file`). |
| POST | `/cv/import/linkedin` | Instructions d'export PDF LinkedIn. |

Les CV exposent `template_key`, `accent_color`, `font_family`, `font_size` (8–14),
`line_spacing` (1,0–2,0), `language` (`fr`/`en`), le statut, la photo et le contenu structuré
(`basics` dont adresse, naissance, nationalité, permis et situation matrimoniale, `summary`,
`experiences`, `education`, `skills`, `languages`, `certifications`, `interests`,
`custom_sections`).

## Exemples

### Importer un document

```bash
curl -X POST http://localhost:8000/api/v1/documents \
  -H "Authorization: Bearer $TOKEN" \
  -H "X-Organization-Id: $ORG_ID" \
  -F "file=@rapport.pdf" \
  -F "title=Rapport trimestriel"
```

### Créer une tâche

```bash
curl -X POST http://localhost:8000/api/v1/tasks \
  -H "Authorization: Bearer $TOKEN" \
  -H "X-Organization-Id: $ORG_ID" \
  -H "Content-Type: application/json" \
  -d '{"title":"Préparer le comité","priority":"high","due_date":"2026-12-20"}'
```

### Exporter un rapport en PDF

```bash
curl -L "http://localhost:8000/api/v1/reports/$REPORT_ID/export?format=pdf" \
  -H "Authorization: Bearer $TOKEN" \
  -H "X-Organization-Id: $ORG_ID" \
  -o rapport.pdf
```
