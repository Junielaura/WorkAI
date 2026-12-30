# Limites connues et écarts

## Synthèse honnête

SmartWork AI couvre le cycle documentaire, l'analyse, le reporting, les tâches, les workflows,
la monétisation et un ensemble de capacités. Certaines intégrations restent volontairement
locales, optionnelles ou partielles. Ce document liste les limites à connaître avant une mise en
production.

## Intelligence artificielle

- **Ollama/LLM optionnel** : sans fournisseur configuré, l'assistant fonctionne en mode extractif
  (recherche de passages), pas en génération libre.
- **Embeddings optionnels** : `EMBEDDINGS_ENABLED=false` entraîne un repli textuel ; la qualité de
  recherche sémantique est réduite.
- **Pas de fine-tuning** ni d'entraînement de modèle.
- **Prévisions** : régression linéaire déterministe et z-score. Pas de modèle saisonnier, ARIMA,
  Prophet ou apprentissage profond.
- **Classification** : heuristique par mots-clés, corrigeable manuellement. Pas de classifieur ML.

## Documents et OCR

- L'OCR dépend de **Tesseract** installé sur l'hôte/conteneur. Sans lui, les PDF sans couche texte
  échouent explicitement.
- Les formats supportés sont PDF, DOCX, XLSX et CSV. Pas de PPTX à l'import, pas d'images brutes.
- La taille maximale dépend de `MAX_UPLOAD_MB` et du reverse proxy.
- Les fichiers sont stockés localement par défaut ; le multi-réplica nécessite un stockage partagé.

## Facturation et paiements

- Les offres, abonnements, quotas, crédits, paiements et factures applicatives sont persistés.
- `MockProvider` est le fournisseur par défaut pour le développement. Il marque immédiatement le
  paiement comme réussi sans encaissement; il ne doit pas être présenté comme un paiement réel.
- `StripeProvider` prend en charge Checkout pour les changements d'offre et achats de crédits,
  ainsi que la vérification de signature des webhooks. Il nécessite `BILLING_PROVIDER=stripe`,
  `STRIPE_SECRET_KEY`, `STRIPE_WEBHOOK_SECRET` et les prix Stripe configurés pour les offres.
- Il n'y a pas de facture fiscale conforme, de prélèvement géré hors du flux Checkout, ni
  d'intégration d'un autre prestataire ou du mobile money. Les crédits sont un compteur
  applicatif, pas une monnaie remboursable.

## Workflows et automatisation

- Déclenchement **manuel** ou **planifié horaire** (`trigger_type="schedule"`, exécuté par le
  service `beat` via `smartwork.workflows.run_scheduled`). Pas de déclencheur événementiel
  (webhook entrant, message, changement de statut).
- Types d'étape limités : création de tâche, notification, no-op.
- Pas de branchement conditionnel, boucle, approbation multi-niveaux ni compensation.
- Les connecteurs `http`/`webhook` peuvent être **testés à la demande** via
  `POST /api/v1/connectors/{id}/test`, avec garde SSRF (schéma http/https, blocage des réseaux
  privés/loopback sauf `CONNECTOR_ALLOWED_HOSTS`). Aucun appel sortant automatique n'est déclenché
  à la création d'un connecteur. Les flux OAuth et le chiffrement des secrets de connecteur ne
  sont pas implémentés.
- L'idempotence est garantie par clé fournie ; les exécutions planifiées utilisent une clé
  horaire pour éviter les doublons.

## CV

- Import **PDF et DOCX uniquement** ; pas d'OCR pour les CV scannés, pas d'ODT/RTF.
- Le parseur déterministe reconnaît les dates en français et en anglais (mois abrégés,
  « présent/aujourd'hui »), l'adresse, la date de naissance, la nationalité, le permis et la
  situation matrimoniale ; les mises en page exotiques peuvent nécessiter des corrections.
- Taille de texte (8–14 pt) et interligne (1,0–2,0) s'appliquent à l'aperçu et aux exports.
- **LinkedIn** : aucun scraping ni OAuth. L'utilisateur exporte son profil en PDF depuis
  LinkedIn puis l'importe ; le parcours est guidé dans l'interface.
- Lettres de motivation disponibles (page dédiée + raccourci depuis le CV) avec génération
  IA et export PDF/DOCX ; traduction FR⇄EN du CV en copie non destructive. La qualité dépend
  du LLM local (`mistral`), d'où l'aperçu avant application. Restent absents : éditeur
  drag&drop, réécriture globale par IA, lien public et versioning.
- Photos JPEG/PNG/WebP de 2 Mo maximum, stockées localement comme les autres fichiers.
- Les CV sont **privés par utilisateur** : aucune visibilité organisation ou administrateur.
- Les modèles sont des mises en page maison (aucune ressource propriétaire copiée).

## Collaboration

- Les commentaires existent sur les tâches. Pas de commentaires génériques sur documents,
  rapports ou dashboards.
- Pas de réactions emoji, mentions, temps réel, notifications push ni e-mail.
- Pas d'invitation par e-mail : l'ajout de membre exige un compte existant.

## Marketplace

- Les annonces et installations sont persistées. Les annonces suivent un cycle de soumission et
  de modération par un administrateur plateforme avant publication.
- Le Marketplace ne propose pas encore de paiement, de licence automatisée ni de statistiques
  commerciales pour les annonces.

## Voix et accessibilité

- La dictée et la lecture à voix haute utilisent les API vocales du navigateur. Le support varie
  selon le navigateur, la langue et la disponibilité des voix installées; aucune transcription
  ni synthèse vocale côté serveur n'est fournie.
- Les graphiques sont des SVG maison interactifs ; pas de bibliothèque de charts avancée.
- L'accessibilité clavier est prise en charge sur les contrôles principaux, sans audit WCAG formel.

## API et architecture

- API REST uniquement ; pas de GraphQL, pas de webhooks publics sortants.
- Métriques Prometheus **en mémoire** par processus, sans persistance.
- Journal d'audit en base, sans export SIEM natif ni rétention automatique.
- Le stockage local n'est pas chiffré au repos par l'application ; chiffrez le volume au niveau
  infrastructure.
- Pas de rate limiting applicatif global, pas de WAF intégré.

## Tests et qualité

- Tests backend : pytest sur SQLite en mémoire ; les spécificités PostgreSQL/pgvector ne sont pas
  toutes couvertes.
- Tests frontend : Vitest sur utilitaires ; pas de couverture complète des composants.
- E2E : scénarios Playwright publics, d'authentification et de CV ; les parcours métier
  complets restent à étendre.
- CI : lint, typage, tests unitaires et build ; l'E2E n'est pas exécuté dans la CI par défaut.

## Écarts documentaires historiques

- `Prompt.md` se présente comme v3.0, le cahier des charges comme v2.0 et la conception comme
  v1.1. Ce dépôt suit le comportement implémenté et documenté ici.
- Le module 7 (tâches/workflows) figure dans le prompt mais était absent de la conception
  initiale ; il est désormais implémenté.
- Certains documents mentionnent ChromaDB ou S3 ; l'implémentation utilise `pgvector` et un
  stockage local abstrait.
- Les bibliothèques TanStack Query, React Hook Form, Zod, Recharts et React Flow ne sont pas
  utilisées ; l'interface s'appuie sur React, des formulaires contrôlés et des SVG natifs.

## Recommandations avant production

1. Connecter un prestataire de paiement si la facturation est commerciale.
2. Externaliser le stockage et les sauvegardes.
3. Mettre en place rate limiting, WAF et alerting.
4. Ajouter des tests E2E authentifiés et une couverture frontend plus large.
5. Remplacer les heuristiques par des modèles évalués si la qualité l'exige.
6. Mettre en place une politique de rétention et d'export du journal d'audit.
