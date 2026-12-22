# Design — Correctifs import : titres possessifs, langues scindées, OCR tesseract, text boxes DOCX

Date : 2026-12-15
Statut : approuvé par l'utilisateur (2026-12-15, « Oui, les 4 correctifs »), en attente de relecture du spec.
Périmètre : backend uniquement (`cv_import.py`, `extraction.py`, `Dockerfile`) + tests backend. Aucun commit sans confirmation explicite.

## 1. Contexte et preuves

Audit du 2026-12-15 (CV synthétique désordonné passé dans le conteneur backend réel) :

- ✅ Nom/titre secourus, titre décoré « EXPÉRIENCE PROFESSIONNELLE — … » rangé, formation détectée, résumé propre.
- ❌ `MES COMPÉTENCES TECHNIQUES : Kubernetes, AWS, Terraform, Scrum` → **compétences perdues** (`SKILLS: []`) : le possessif « MES » empêche le match d'alias (exact et préfixe exigent l'alias en tête).
- ❌ `Français : natif` + `Anglais : courant (TOEIC 850)` → **un seul item** « Français : natif Anglais : courant » (niveau TOEIC 850) : `_split_items` joint toutes les lignes par des espaces puis ne découpe que sur `,;•·|/` — sans séparateur entre les deux lignes, elles fusionnent.
- ❌ `tesseract` **absent** du conteneur backend (`command -v tesseract` échoue) : `_ocr_pdf_page` (extraction.py:140) retourne silencieusement « » pour les pages scannées → import vide sur PDF scannés.
- ❌ Zones de texte DOCX non lues : `_extract_docx` lit paragraphes et tableaux python-docx ; le contenu en `w:txbxContent` (text boxes Word, fréquentes dans les CVs mis en forme en colonnes) est ignoré.

## 2. Correctif 1 — Titres possessifs (`cv_import.py`, `_section_key`)

Avant le matching d'alias (chemin exact, `:` et préfixe), retirer un éventuel token possessif/déterminatif en tête de la ligne normalisée quand le reste commence par un alias connu :

- Tokens retirés (un seul, en tête) : `mes`, `mon`, `ma`, `my`, `les`, `des`.
- Conditions : la ligne après retrait doit matcher un alias par les règles existantes (exact ou préfixe gardé) ; le `remainder` est calculé comme aujourd'hui à partir de la ligne nettoyée correspondante.
- Exemples couverts : « MES COMPÉTENCES TECHNIQUES : … » → skills ; « Mes expériences » → experiences ; « Mon parcours » → experiences (alias existant).
- Garde-fous inchangés : les règles anti-faux-positifs du préfixe (longueur / séparateur / majuscules) s'appliquent après retrait.

## 3. Correctif 2 — Langues scindées par ligne (`cv_import.py`)

Les langues se construisent **ligne par ligne** au lieu de `_split_items` jointif :

- Chaque ligne non vide de la section `languages` est un candidat item (puis découpage interne sur `,;•·|` si la ligne contient plusieurs langues séparées par virgule/point-virgule).
- « Français : natif » et « Anglais : courant (TOEIC 850) » → 2 items, niveaux natif/courant correctement associés par `_parse_language` existant.
- Inchangé : skills/interests/qualities conservent `_split_items` actuel.

## 4. Correctif 3 — OCR fonctionnel (`Dockerfile`, `extraction.py` si besoin)

- Installer `tesseract-ocr` **et** `tesseract-ocr-fra` (données français) dans la même couche apt que `antiword` (Dockerfile:10).
- Vérifier le comportement de `page.get_textpage_ocr()` (PyMuPDF) avec tesseract présent : langues par défaut `eng` — passer `lang="eng+fra"` si l'API le permet dans la version installée, sinon comportement par défaut inchangé (l'anglais reste la base, le français se dégrade proprement).
- Le repli OCR ne se déclenche que si la page n'a aucun texte natif (comportement actuel conservé). Aucun changement de contrat.

## 5. Correctif 4 — Zones de texte DOCX (`extraction.py`, `_extract_docx`)

Après les paragraphes et tableaux actuels, extraire les zones de texte du corps du document :

- Parcourir `document.element.body.iter()` pour les éléments `w:txbxContent` (via `qn("w:txbxContent")` de python-docx).
- Pour chaque zone : regrouper les textes `w:t` par paragraphe `w:p` descendant → lignes ; émettre un `ExtractedBlock` par zone (`locator="textbox {n}"`), dans l'ordre du document.
- Déduplication : les mêmes zones existent souvent deux fois dans le XML (`mc:AlternateContent`/`mc:Choice` DrawingML + `mc:Fallback` VML avec `w:txbxContent` redondant). Ne conserver que les zones **hors** `mc:Fallback` quand un jumeau existe ; à défaut de structure AlternateContent, dédupliquer les blocs au texte identique consécutif. Objectif : aucun contenu perdu, aucun doublon dans le parseur.
- Échec défensif : toute erreur sur cette étape = ignorée silencieusement (l'extraction paragraphes/tableaux reste valide).

## 6. Tests (backend, pytest)

Régressions construites sur les cas prouvés de l'audit :

1. Titres possessifs : « MES COMPÉTENCES TECHNIQUES : Kubernetes, AWS, Terraform, Scrum » → skills remplies ; « Mes expériences » → experiences. + le CV synthétique complet de l'audit (nom, titre, expérience NovaTech, formation, langues, résumé) vérifié champ par champ.
2. Langues : deux lignes → deux items avec bons niveaux ; une ligne « Anglais, Espagnol » → deux items.
3. OCR : test unitaire borné — la présence de tesseract se vérifie au déploiement (smoke conteneur) ; unitaire : page PDF sans texte natif → `_ocr_pdf_page` ne lève pas et retourne une chaîne (vide si tesseract absent en CI locale, texte si présent — assertion souple : pas d'exception). Le smoke réel se fait sur l'image rebuildée (PDF image généré sans texte → texte extrait non vide).
4. Text boxes DOCX : DOCX construit en test avec une zone de texte insérée en XML brut (`docx.oxml.parse_xml` avec namespaces du document) contenant lignes « Coordonnées / a@b.com » → `extract_blocks` contient le bloc dans l'ordre, sans doublon.
5. Suites existantes vertes (`test_cv_import.py`, `test_extraction.py`, `test_cv.py`, suite complète).

## 7. Critères d'acceptation

1. Les 4 cas de l'audit passent : compétences « MES … » retrouvées, langues scindées, PDF scanné OCRisé dans le conteneur rebuildé, contenu en zone de texte DOCX importé sans doublons.
2. Aucune régression : suites backend complètes vertes, exports/imports existants inchangés.
3. Images backend+frontend rebuildées ; `/cv` et `/health` en 200 ; smoke OCR et text-box vérifiés dans le conteneur rebuildé.

## 8. Limites connues (inchangées)

- Parseur déterministe sans LLM : les mises en forme exotiques restent approximatives (warnings conservés).
- OCR : qualité dépendante de la résolution du scan ; lignes issues d'OCR potentiellement mal découpées (titres non reconnus → redistribution heuristique existante).
- Zones de texte imbriquées dans les en-têtes/pieds DOCX : hors périmètre (corps uniquement, comme les paragraphes actuels).
