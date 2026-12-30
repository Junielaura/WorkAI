# Guide utilisateur

## 1. Créer un compte

1. Ouvrez `/register`.
2. Renseignez votre nom, votre e-mail, un mot de passe et le nom de votre organisation.
3. Vous devenez propriétaire d'un espace isolé, avec l'offre Free et 100 crédits IA.

## 2. Tableau de bord

La vue d'ensemble affiche les compteurs réels de votre organisation : membres, documents,
dashboards, rapports. Les étapes « Premiers pas » se cochent automatiquement.

## 3. Documents

- Importez un **PDF, DOCX, XLSX ou CSV**.
- Le document est validé, analysé, classé puis indexé. Les états visibles sont : Reçu, Validation,
  Traitement, Indexation, Prêt, Échec, Annulé.
- La classification est déterministe : Rapport, Facture, Tableau de données, Compte rendu,
  Administratif, Autre. Vous pouvez la corriger depuis le panneau de détail.
- En cas d'échec, **Relancer** retraite la dernière version. Pendant le traitement, **Annuler**
  arrête l'indexation.
- La recherche renvoie des extraits avec leur source (page, feuille ou localisation).

## 4. Assistant IA

- Créez une conversation, choisissez un agent, posez votre question.
- Les réponses s'appuient sur vos documents indexés et citent les extraits utilisés.
- Le bouton micro permet la dictée si votre navigateur supporte la Web Speech API (Chrome/Edge).
- Sans fournisseur LLM configuré, le mode extractif renvoie les passages les plus pertinents.

## 5. Copilot

Le Copilot transforme une demande en mission multi-étapes. Vous pouvez approuver, refuser ou
suivre les étapes. Les missions et leurs traces sont conservées.

## 6. Dashboards

1. Importez un jeu de données tabulaire (CSV/XLSX) ou utilisez un document tabulaire.
2. Créez un tableau de bord, ajoutez des KPI (somme, moyenne, min, max, count…).
3. Filtrez par période et visualisez la série avec le graphique interactif (survol, focus clavier,
   valeurs détaillées).
4. Exportez le dashboard ou le dataset en JSON/CSV.

## 7. Livrables et rapports

- **Livrables** : générez un document structuré à partir de sources documentaires.
- **Rapports** : choisissez la fréquence (quotidien, hebdomadaire, mensuel), les sources et les
  contrôles.
- Cycle de vie : brouillon → généré → approuvé/rejeté → publié → archivé.
- Exports disponibles : JSON, CSV, **DOCX, PDF, XLSX**.
- Les contrôles de complétude et de fraîcheur sont affichés avant validation.

## 8. Mon CV

- Ouvrez `/cv` depuis le menu latéral (« Mon CV »), puis déployez « Mon CV » pour accéder aux
  pages dédiées : Analyse ATS (`/cv/analysis`), Correspondance avec une offre
  (`/cv/job-match`), Suggestions IA (`/cv/suggestions`), Historique (`/cv/history`), Partage
  public (`/cv/share`), Commentaires (`/cv/comments`), Collaborateurs (`/cv/collaborators`),
  Import OCR (`/cv/import`) et LinkedIn (`/cv/linkedin`).
- Chaque page travaille sur le **CV courant** choisi dans le sélecteur en haut de page. Le choix
  est mémorisé et partagé entre les pages (et transmis à l'éditeur via `?resume=<id>`) ; le
  bouton « Ouvrir dans l'éditeur » revient à `/cv` sur ce CV.
- Analyse ATS : lancez l'analyse pour afficher le score, les contrôles, les mots-clés couverts
  ou manquants et les correctifs prioritaires. Correspondance avec une offre : collez une offre,
  analysez-la et ajoutez les mots-clés manquants à vos compétences ; l'offre est enregistrée
  avec le CV. Suggestions IA : demandez une réécriture à appliquer section par section ou une
  suggestion d'accroche, toujours après prévisualisation.
- Historique : créez, restaurez ou supprimez des versions du CV courant. Partage public : activez
  ou révoquez un lien de lecture seule et copiez-le. Commentaires : ajoutez des commentaires par
  section, résolvez-les ou supprimez-les. Collaborateurs : invitez des éditeurs ou lecteurs et
  retirez-les. Import OCR : déposez un PDF, Word ou une image pour préremplir un CV et choisir
  de remplacer le CV courant ou d'en créer un nouveau. LinkedIn : obtenez les instructions
  d'export PDF ou utilisez l'OAuth lorsqu'il est configuré.
- Créez plusieurs CV nommés ou importez un PDF/DOCX : les informations détectées deviennent
  un brouillon éditable.
- Renseignez vos informations (adresse, naissance, nationalité, situation matrimoniale,
  permis), expériences, formation, compétences, langues, certifications, centres d'intérêt et
  sections personnalisées. L'aperçu se met à jour en direct et affiche toutes ces informations.
- Choisissez un modèle, une couleur d'accent, une police, la taille du texte, l'interligne et
  la langue (français/anglais : les intitulés de sections sont traduits dans l'aperçu et les
  exports). Ajoutez une photo (JPEG/PNG/WebP, 2 Mo maximum).
- Les modifications sont enregistrées automatiquement. Chaque CV est privé à votre compte.
- Cliquez sur **Télécharger** pour obtenir le PDF ; **DOCX** reste disponible. Pour LinkedIn,
  exportez d'abord votre profil en PDF depuis LinkedIn, puis importez ce fichier via
  « Importer ».

## 9. Tâches

- Créez une tâche avec priorité, échéance et assigné.
- Changez son statut dans le tableau Kanban : À faire, En cours, En revue, Terminé, Annulé.
- Ouvrez une tâche pour lire sa description et ajouter des commentaires.
- Les lecteurs peuvent consulter mais pas modifier.

## 10. Automations

1. Créez un workflow avec des étapes « créer une tâche » et/ou « notification ».
2. **Valider** vérifie la structure.
3. **Simuler** affiche les actions sans effet de bord.
4. **Publier** rend le workflow exécutable.
5. **Exécuter** lance les actions. Une clé d'idempotence évite les doublons.
6. **Historique** affiche les exécutions et les erreurs.

## 11. Knowledge Hub

- Rédigez des procédures, guides ou bonnes pratiques.
- Ajoutez des tags et recherchez par titre/contenu.
- Publiez ou dépubliez un article.

## 12. Intelligence

- Collez une série de valeurs numériques.
- L'application calcule une prévision linéaire, la tendance, la qualité (R²), les anomalies et les
  statistiques descriptives.
- Chaque analyse est enregistrée dans l'organisation courante et peut être consultée dans
  l'historique.
- Tout est calculé localement, sans appel à un service externe.

## 13. Marketplace

Installez un modèle de workflow publié. Il est créé en brouillon dans Automations ; vous devez le
valider et le publier avant de l'exécuter. Les personnes autorisées peuvent aussi proposer un
workflow au catalogue; une annonce est visible après approbation par un modérateur plateforme.

## 14. Connecteurs

Déclarez un webhook, un accès HTTP, un import CSV ou un connecteur manuel. Les connecteurs HTTP et
webhook actifs peuvent être testés à la demande; les domaines privés sont bloqués par sécurité.
Aucun appel sortant automatique n'est lancé à la création.

## 15. Activité

Consultez l'historique des actions de votre organisation. Le journal est également disponible via
l'API pour vos outils de conformité.

## 16. Paramètres et facturation

- Consultez votre profil depuis le menu de l'avatar dans la barre supérieure (ou la carte Profil
  des paramètres), puis utilisez « Modifier le profil » pour renseigner ou mettre à jour votre
  nom complet et votre adresse e-mail.
- Déconnectez-vous depuis le menu du profil, l'icône de l'en-tête ou le bouton « Déconnexion » de
  la carte Profil.
- Consultez votre organisation.
- Ajoutez des membres existants avec un rôle.
- Consultez l'offre active, la consommation et les crédits IA restants.

## Raccourcis et accessibilité

- Navigation clavier sur les graphiques et les formulaires.
- Libellés ARIA sur les filtres, boutons et graphiques.
- Thème clair/sombre via le bouton d'en-tête.
