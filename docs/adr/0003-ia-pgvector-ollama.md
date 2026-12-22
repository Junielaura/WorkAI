# ADR 0003 — Stack IA : pgvector + abstraction LLMProvider (Ollama par défaut)

- **Statut :** accepté
- **Date :** 2026-12-10

## Contexte

La cible impose des réponses documentaires sourcées, une abstention explicite et des calculs
déterministes. Le document de conception évoque ChromaDB au démarrage et pgvector en évolution ;
le prompt laisse l'arbitrage. Le projet doit pouvoir fonctionner en local sans dépendre d'un
fournisseur cloud payant, tout en restant compatible avec une API externe ultérieure.

## Décision

- **Base vectorielle : PostgreSQL + pgvector.** Un seul service de stockage transactionnel,
  sauvegardes et isolation tenant dans la même base ; pas de service vectoriel séparé à exploiter.
- **LLM : abstraction `LLMProvider`.** Une interface commune (génération, embeddings,
  streaming, comptage de tokens) avec :
  - implémentation **Ollama locale** par défaut (Chat + embeddings) ;
  - implémentation « API compatible » configurable pour la production.
- **Invariants :**
  - Les valeurs numériques de référence proviennent d'un moteur de calcul déterministe, jamais du LLM.
  - Les réponses documentaires citent leurs sources (document, page/feuille/paragraphe) et
    s'abstiennent si la preuve est insuffisante.
  - La métrologie (tokens, latence, coût estimé) est enregistrée par appel.

## Alternatives écartées

- **ChromaDB** : service supplémentaire, persistance et isolation tenant à recâbler, pas de
  transactions communes avec les données métier.
- **Appel direct à un fournisseur cloud** : dépendance et coûts non maîtrisés dès le socle.

## Conséquences

- La dimension d'embedding est configurable (`EMBEDDING_DIM`, 768 par défaut) et doit correspondre
  au modèle choisi.
- Les migrations activent l'extension `vector` et créent les index adaptés au lot 2.
- Le fournisseur LLM est remplaçable sans modifier les services métier.
- Le module `ai/` doit exposer une interface stable avant toute intégration RAG.
