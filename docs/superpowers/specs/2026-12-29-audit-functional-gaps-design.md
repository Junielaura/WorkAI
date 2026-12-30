# Corrections des écarts fonctionnels de l'audit

## Objectif

Rendre cohérents les parcours existants avec leurs API persistantes et retirer les comportements de démonstration qui restent accessibles. Préserver les changements déjà présents dans le dépôt, l'isolation par organisation et les contrôles RBAC.

## Périmètre et décisions

1. **Administration** : garder l'accès Membres et rendre visibles les trois sections admin réelles (offres, audit, factures). Corriger le texte/la navigation en fonction des écrans et endpoints existants, sans ajouter de tableaux de bord fictifs.
2. **Marketplace** : l'API durable (annonces, statuts de modération, installations) est la source de vérité. Remplacer les anciennes routes du catalogue statique par des appels au service persistant; exposer dans l'interface la soumission d'un workflow et la file admin de modération, avec motif obligatoire lors d'un rejet. Toute décision reste auditée et protégée par autorisation.
3. **Paiements** : conserver l'abstraction existante Stripe/Mock et le flux Checkout/webhook. Corriger les documents afin qu'ils décrivent les limites effectives et l'identification du mode Mock; ne pas prétendre que le fournisseur est choisi/activé sans configuration.
4. **Connect** : permettre depuis l'interface de lancer le test déjà exposé par l'API, afficher son résultat/erreur et refuser l'exécution des connecteurs désactivés. Les connecteurs demeurent déclenchés à la demande; OAuth complet, stockage chiffré des secrets et exécution automatique ne font pas partie de ce correctif.
5. **Prévisions** : supprimer la série codée en dur de la route de prévision. Accepter les valeurs/horizon fournis, calculer avec la fonction déterministe existante et persister les analyses tenant-scoped dans les modèles prévus; ajouter lecture d'historique si nécessaire au parcours courant. Ne pas annoncer une prévision saisonnière.
6. **Voix** : conserver la dictée du navigateur et brancher les contrôles de synthèse vocale existants aux réponses de l'assistant, avec arrêt/état et gestion des navigateurs sans support.

## Architecture et flux

Les changements réutilisent les services et modèles existants : Marketplace persistant, PaymentProvider, analyse linéaire déterministe et hook vocal navigateur. Les routes restent responsables des permissions, du contexte organisation et de la validation; l'interface appelle les API et présente les erreurs sans inventer de résultat. Les migrations ne sont ajoutées que si le modèle de prévision actuel ne peut pas être corrigé par une migration compatible.

## Critères d'acceptation

- Aucune route Marketplace publique/organisation ne renvoie plus le tableau statique de capacités; l'installation et la publication utilisent les annonces persistées.
- Un auteur peut soumettre une annonce; seul un modérateur plateforme peut approuver/rejeter; le rejet exige un motif et la décision est traçable.
- Une personne autorisée peut tester un connecteur actif depuis l'interface et lire un résultat ou une erreur; un connecteur désactivé ne s'exécute pas.
- Une prévision dépend uniquement des valeurs reçues, est enregistrée pour l'organisation courante et peut être relue sans fuite inter-tenant.
- Les réponses assistant peuvent être lues à voix haute et la lecture peut être arrêtée; absence d'API navigateur signalée proprement.
- La doc paiement correspond au flux réellement branché et distingue explicitement Mock de Stripe configuré.
- Les trois sections admin naviguent vers des pages fonctionnelles; les membres restent accessibles.

## Vérification

Exécuter les tests ciblés backend/frontend modifiés, puis les contrôles de typage/lint concernés. Ajouter des cas de régression pour la route Marketplace legacy, modération, statut Connect, persistance/isolation des prévisions et synthèse vocale. Aucun appel à un fournisseur de paiement live ne sera effectué.
