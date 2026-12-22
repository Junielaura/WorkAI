# Guide administrateur

## Rôles et permissions

| Rôle | Portée |
| --- | --- |
| `owner` | Toutes les permissions, y compris facturation et administration. |
| `admin` | Membres, documents, dashboards, rapports, tâches, workflows, facturation. |
| `collaborator` | Documents, dashboards, rapports, tâches, workflows et connecteurs. |
| `validator` | Lecture + validation des rapports ; lecture des tâches et workflows. |
| `reader` | Lecture seule des documents, dashboards, rapports, tâches et workflows. |

Toutes les permissions sont vérifiées **côté serveur** via `require_permission`. L'interface ne
fait que masquer les actions interdites.

## Gérer les membres

1. L'utilisateur doit d'abord créer son compte sur `/register`.
2. Ouvrez **Paramètres** puis ajoutez son e-mail avec le rôle souhaité.
3. Pour retirer un accès, supprimez le membre via l'API
   `DELETE /api/v1/organizations/current/members/{user_id}` (si activé dans votre version) ou
   désactivez son compte.

Limitation actuelle : il n'y a pas d'envoi d'e-mail d'invitation ; l'ajout fonctionne uniquement
pour un compte existant.

## Offres, quotas et crédits

- Trois offres publiques sont créées automatiquement.
- L'abonnement Free est attribué à l'inscription.
- `GET /api/v1/billing/usage` retourne la consommation (documents, dashboards, rapports, membres,
  crédits) et les limites de l'offre.
- `POST /api/v1/billing/change-plan` change l'offre (permission `billing:manage`).
  Le solde de crédits IA est ajusté en fonction des caractéristiques de la nouvelle offre.
- `POST /api/v1/billing/credits/consume` débite des crédits (usage système ou administrateur).
- `GET /api/v1/billing/credits/transactions` affiche l'historique.
- `GET /api/v1/billing/payment-provider` retourne le fournisseur de paiement actif
  (par défaut `Mock`, configurable via `BILLING_PROVIDER`).

Le paiement en ligne n'est pas connecté à un prestataire : les offres et abonnements sont gérés
en base, sans capture de carte bancaire.

## Connecteurs

Menu **Connecteurs**. Types disponibles : `webhook`, `http`, `csv`, `manual`.

- La configuration est un objet JSON stocké tel quel.
- Ne stockez pas de secrets en clair : utilisez des références à des variables d'environnement.
- Les connecteurs sont des déclarations de configuration ; aucun appel sortant automatique n'est
  exécuté dans cette version.

## Workflows et modèles

1. **Automations** : créez un workflow (tâche et/ou notification), validez-le, simulez-le,
   publiez-le puis exécutez-le.
2. Une clé d'idempotence empêche de rejouer deux fois la même exécution.
3. **Marketplace** : installez un modèle, il arrive en brouillon dans Automations.

Les workflows sont déclenchés manuellement. La planification automatique (cron) n'est pas encore
activée.

## Journal d'audit

Le menu **Activité** affiche les actions sensibles : inscription, documents, tâches, workflows,
connecteurs, marketplace. Les journaux sont également consultables via
`GET /api/v1/activity` (permission `org:read`).

## Sauvegarde et restauration

```bash
./scripts/backup.sh                      # crée backups/<timestamp>/
./scripts/restore.sh backups/<timestamp> # restauration interactive
```

La sauvegarde contient un dump PostgreSQL et le répertoire de stockage des fichiers. Testez la
restauration sur un environnement de préproduction avant de vous y fier.

## Supervision

- `GET /health` : sonde de vie.
- `GET /metrics` : format Prometheus (uptime, compteurs HTTP en mémoire).
- Logs JSON structurés sur stdout ; collectez-les avec votre plateforme habituelle.

Les métriques sont locales au processus : avec plusieurs réplicas, agrégez-les côté Prometheus.

## Sécurité opérationnelle

- Changez `SECRET_KEY` et les mots de passe par défaut.
- Terminez TLS au reverse proxy (voir `docs/DEPLOYMENT.md`).
- Restreignez `CORS_ORIGINS` au domaine réel.
- Sauvegardez avant chaque migration et vérifiez `alembic current`.
- Ne commitez jamais `.env`, les dumps ou le répertoire `backend/storage/`.
