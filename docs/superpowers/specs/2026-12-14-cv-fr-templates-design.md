# Spécification — Modèles de CV cv.fr (module `cv`)

- **Date** : 2026-12-14
- **Statut** : Approuvé (design validé par l'utilisateur)
- **Périmètre** : évolution du constructeur de CV existant (FastAPI + Next.js)

## 1. Contexte et objectif

Le constructeur de CV actuel propose 3 modèles (`classic`, `modern`, `minimal`). L'objectif est
de couvrir les 12 modèles publics de cv.fr afin que l'utilisateur puisse :

1. choisir parmi 12 modèles dans l'éditeur ;
2. voir immédiatement son CV dans le modèle choisi ;
3. générer le PDF et le DOCX exactement dans ce modèle ;
4. importer un PDF/DOCX et appliquer à ce CV importé le modèle courant (sinon Classique).

Les modèles sont des **mises en page maison inspirées des catégories publiques cv.fr** :
aucun asset, capture ou fichier propriétaire n'est copié.

## 2. Décisions verrouillées

| Sujet | Décision |
|-------|----------|
| Nombre de modèles | **12** |
| Architecture | **4 familles** de mise en page déclinées en 12 modèles |
| Fidélité | Design inspiré, pas de copie pixel des visuels cv.fr |
| Aperçu / PDF / DOCX | Même modèle et même contenu partout |
| DOCX des modèles riches | Rendu fidèle via tableaux Word |
| CV importé | Reprend modèle, couleur, police, taille, interligne et langue du CV courant ; sinon Classique |
| Compatibilité | `minimal` est migré vers `simple` ; aucun CV perdu |
| Photo | Carrée ou circulaire selon le modèle |

## 3. Les 12 modèles

| Clé | Nom | Famille | Photo | Signature |
|-----|-----|---------|-------|-----------|
| `classic` | Classique | Classique | Carrée | Sobre, filets fins, encadrés subtils |
| `professional` | Professionnel | Classique | Carrée | Serif, en-tête sombre, traditionnel |
| `simple` | Simple | Classique | Aucune | Minimalisme, beaucoup d'espace |
| `elegant` | Élégant | Classique | Carrée | En-tête centré, serif, filets doubles |
| `luxe` | Luxe | Classique | Carrée | Serif, grandes marges, intitulés espacés |
| `vertical` | Vertical | Colonne latérale | Carrée | Barre latérale accentuée |
| `circular` | Circulaire | Colonne latérale | Circulaire | Photo ronde dans la barre latérale |
| `metro` | Metro | Colonne latérale | Carrée | Blocs de couleur empilés |
| `horizontal` | Horizontal | Bandeau | Carrée | En-tête pleine largeur |
| `modern` | Moderne | Bandeau | Carrée | Bandeau teinté, règles accentuées |
| `informel` | Informel | Bandeau | Carrée | Bandeau audacieux, composition décalée |
| `chrono` | Chrono | Timeline | Carrée | Dates à gauche, ligne et points |

Accents et polices par défaut :

| Modèle | Accent | Police |
|--------|--------|--------|
| `classic` | `#2563EB` | helvetica |
| `professional` | `#1E3A8A` | georgia |
| `simple` | `#374151` | helvetica |
| `elegant` | `#7C2D12` | georgia |
| `luxe` | `#111827` | georgia |
| `vertical` | `#0F766E` | helvetica |
| `circular` | `#7C3AED` | helvetica |
| `metro` | `#EA580C` | helvetica |
| `horizontal` | `#2563EB` | calibri |
| `modern` | `#0F766E` | helvetica |
| `informel` | `#DB2777` | helvetica |
| `chrono` | `#2563EB` | calibri |

Le choix d'un modèle ne remplace jamais la couleur, la police, la taille, l'interligne ou la
langue déjà choisis par l'utilisateur. Les valeurs par défaut servent à la création et à
l'affichage des vignettes.

## 4. Répartition des sections

- **Classique / Bandeau / Timeline** : une colonne ; ordre Profil, Expériences, Formation,
  Compétences, Langues, Certifications, Centres d'intérêt, sections personnalisées.
- **Colonne latérale** : barre latérale avec contact, naissance/nationalité/permis/situation
  matrimoniale, compétences, langues, centres d'intérêt ; colonne principale avec profil,
  expériences, formation, certifications et sections personnalisées.
- **Timeline** : en-tête standard ; expériences et formation avec dates dans une gouttière
  gauche, ligne verticale et points accentués.

Tous les champs existants restent affichés : adresse, naissance, nationalité, permis, situation
matrimoniale, URL de certification, catégorie de compétence.

## 5. Architecture backend

`backend/app/modules/cv/renderers.py` devient un paquet :

```
backend/app/modules/cv/renderers/
  __init__.py     # TEMPLATES, render_pdf, render_docx (API publique inchangée)
  common.py       # libellés, dates, contacts, photo, styles partagés
  pdf.py          # dispatch PDF par famille
  docx.py         # dispatch DOCX par famille
```

- `TEMPLATES` porte `key`, `name`, `description`, `family`, `default_accent`,
  `default_font`, `supports_photo`, `circular_photo`.
- `render_pdf` et `render_docx` gardent leur signature actuelle et dispatchent selon
  `family`.
- PDF : `Table`/`KeepInFrame` pour les colonnes, en-tête en bandeau, timeline en tableau
  date/contenu ; barre latérale sur la première page, pages suivantes en pleine largeur.
- DOCX : tableaux pour les colonnes et bandeaux, largeurs et couleurs de cellule, timeline
  avec bordure gauche accentuée.
- Photo circulaire : masque PNG généré avec Pillow (déjà installé via reportlab, ajouté
  explicitement aux dépendances).
- `router.py` expose les nouveaux champs de `TemplateOut` ; `schemas.py` étend
  `TemplateKey` aux 12 clés et ajoute `CvTemplateFamily`.

Aucune colonne de base de données n'est ajoutée. La migration
`0014_cv_templates` remplace uniquement `template_key = 'minimal'` par `'simple'`.

## 6. Architecture frontend

- `lib/cv-api.ts` : `CvTemplateFamily`, champs `family` et `default_font` dans `CvTemplate`.
- `lib/cv-templates.ts` : les 12 modèles, métadonnées et valeurs par défaut.
- `components/cv/resume-preview.tsx` : orchestrateur ; dispatch vers 4 composants de famille
  (`preview-classic`, `preview-sidebar`, `preview-banner`, `preview-timeline`), avec des
  helpers partagés pour contacts, expériences, formation, compétences et sections.
- `app/(dashboard)/cv/page.tsx` :
  - sélecteur de modèles à 12 cartes, regroupées par famille et avec vignette schématique ;
  - aperçu mis à jour immédiatement ;
  - import qui reprend `draft` (modèle, couleur, police, taille, interligne, langue), sinon
    les valeurs Classique.
- Le bouton PDF reste « Télécharger » ; DOCX reste disponible.

## 7. Gestion des erreurs

- Clé de modèle inconnue dans une ancienne donnée : fallback Classique, sans erreur 500.
- Migration `minimal` → `simple` avant tout nouvel enregistrement.
- Photo illisible : ignorée sans bloquer l'export.
- Modèle sans photo : la photo est ignorée dans l'aperçu et les exports.
- Contenu long : les colonnes s'étendent sur plusieurs pages ; la barre latérale n'apparaît
  que sur la première page.

## 8. Tests et critères d'acceptation

Backend :

- `/cv/templates` retourne 12 clés, 4 familles et les métadonnées cohérentes.
- Chaque modèle produit un PDF (`%PDF`) et un DOCX (`PK`) valides avec le nom et les
  sections présents.
- Les modèles à colonne, bandeau et timeline conservent Profil, Expériences, Formation,
  Compétences, Langues et Certifications.
- Migration : un CV `minimal` devient `simple`.
- Création, mise à jour, duplication et import conservent le modèle courant.

Frontend :

- Le sélecteur affiche les 12 modèles.
- Choisir un modèle change l'aperçu (barre latérale, bandeau ou timeline visible).
- L'import applique le modèle courant ; sans CV ouvert, Classique.
- L'export PDF/DOCX utilise la clé du modèle choisi.
- Tests Playwright : sélection d'un modèle à colonne, d'un bandeau et de Chrono, puis export.

## 9. Hors périmètre

- Copie pixel-perfect des visuels cv.fr et de leurs assets.
- Modèles premium, facturation ou restrictions d'accès.
- Lettre de motivation, versioning, lien public.
- OCR ou import avec conservation de la mise en page d'origine.
