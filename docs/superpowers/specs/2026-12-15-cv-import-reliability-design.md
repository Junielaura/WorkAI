# Design — Phase 1 : fiabilité de l'import (9 correctifs prouvés)

Date : 2026-12-15
Statut : approuvé dans le programme complet P1→P2→P3 (2026-12-15), en attente de relecture du spec.
Périmètre : backend uniquement (`cv_import.py`, `extraction.py`) + tests backend. Aucun commit sans confirmation explicite.
Contexte : audit `explore` + batterie empirique (2026-12-15). Les correctifs précédents (titres possessifs, langues, scission, caps, photo, OCR, text boxes) sont en place ; cette phase ferme les angles morts restants prouvés ou identifiés par l'audit.

## 1. Téléphone : ne plus capturer les plages de dates

`_PHONE_RE` (cv_import.py:22) matche « 2019 - 2022 » (prouvé : `basics.phone == "2019 - 2022"`, le vrai numéro suivant est ignoré).

- Sélection parmi **tous** les candidats du texte complet : exclure les candidats qui sont des plages de dates (`_DATE_RANGE_RE` ou forme `AAAA - AAAA` pure).
- Exiger ≥ 9 chiffres dans le candidat (ou préfixe `+` international) — « 06 12 34 56 78 » (10) passe, « 2019 - 2022 » (8) est rejeté même hors contexte date.
- Premier candidat valide conservé (comportement actuel).

## 2. Dates : séparateurs flèche et plage slash

`_DATE_RANGE_RE` (cv_import.py:29-34) n'accepte que `-–—` entre années.

- Ajouter `→` (et `>` seul) aux séparateurs de plage.
- Ajouter la forme plage slash `AAAA/AAAA` (après normalisation `_normalize_date_text`, qui ne touche pas `2020/2022` car le mois y est à 4 chiffres — vérifier en test).
- Prouvé attendu : « 01/2020 → 12/2022 » → start 2020-01, end 2022-12 (aujourd'hui end=None).

## 3. Alias de rubriques manquants

Ajouts aux tables d'alias existantes (nullables sans risque, même mécanisme) :

- skills : `hard skills`, `stack technique`, `outils techniques`, `it skills`, `core competencies`, `technical expertise`, `environnement technique` (singulier).
- summary : `executive summary`, `professional summary`, `profil personnel`, `presentation personnelle` (écrire les formes accentuées dans la table brute comme les existants — la normalisation fold les accents).
- languages : `langues parlees`, `language proficiency`.
- certifications : `attestations`, `certifications et licences` (ordre inverse de l'existant).
- interests : `passions`, `activites`.
- qualities : `personnalite`, `atouts personnels`.
- education : `formation continue`, `parcours scolaire`, `etudes et formations`.

Prouvé : « STACK TECHNIQUE » sans jalons directs → compétences perdues aujourd'hui.

## 4. DOCX : ordre du document respecté + formes supplémentaires

`_extract_docx` concatène aujourd'hui en-têtes/pieds → **tous** les paragraphes → **toutes** les tables → **toutes** les zones de texte : une sidebar (table ou zone de texte en haut de CV) arrive après le corps et son contenu est rangé dans la dernière rubrique ouverte.

- Réécrire le parcours du corps en **ordre document** : itérer les enfants directs de `document.element.body` (`w:p` → bloc paragraphe ; `w:tbl` → bloc tableau avec la logique de cellules existante factorisée) dans l'ordre.
- Zones de texte : prélever les `w:txbxContent` **dans l'ordre** au fil du parcours (une zone dans un paragraphe est émise juste après ce paragraphe ; une zone fille de tableau dans son bloc tableau) — conserver la déduplication Choice/Fallback existante (premier gagnant par texte exact, Fallback en second passage global si non émis).
- Formes DrawingML texte (`a:t` hors `txbxContent`, ex. formes simples) : collecter les paragraphes `a:p` non couverts par les zones déjà émises, mêmes dédup. SmartArt (`dgm:`) : hors périmètre assumé.
- En-têtes/pieds : ajouter leurs **tableaux** aux paragraphes actuels (lignes `cell.text` par cellule, ordre ligne par ligne).
- Échec défensif inchangé : toute erreur sur formes/zones → ignorée, le reste de l'extraction reste valide.

## 5. PDF : 3 colonnes + page mixte OCR

- **3 colonnes** (`_pdf_page_text`) : si le 2-colonnes échoue, tenter des découpages en 3 bandes sur les fractions (0,30/0,60), (0,25/0,50), (0,33/0,66) de la largeur, acceptés si chaque bande a ≥2 blocs et ≤1 bloc traversant au total ; ordre : bannières hautes, puis bande gauche, centre, droite (tri y dans chaque bande).
- **Page mixte** : si la page a du texte natif **et** au moins une image ≥100×100 couvrant ≥15% de la surface, OCRiser aussi la page et **ajouter** ses lignes absentes du texte natif (déduplication par ligne normalisée) en bloc séparé après le bloc natif. Page sans image ou texte natif long (≥400 caractères) : comportement actuel inchangé.

## 6. Date de naissance complète

`_parse_birth_date` (cv_import.py) jette le jour (`1991-03`). Stocker `YYYY-MM-DD` quand le jour est connu (`14/03/1991` → `1991-03-14`), `YYYY-MM`/`YYYY` inchangés sinon. Vérifier la compatibilité frontend existante (sélecteurs année/mois de l'éditeur dérivent de la valeur ; aperçu `personalLine`) — si un composant casse sur la forme longue, l'adapter minimalement dans ce chantier (frontend touché seulement pour compatibilité, signalé).

## 7. Adresse multi-lignes + pays libre

Aujourd'hui : une seule ligne, code postal 4-6 chiffres ou `Ville, Pays` avec pays d'une liste fermée de 16 pays.

- Adresse : les lignes d'identité consécutives **avant** la ligne code-postal (hors nom/titre/contacts/méta) sont jointes par `, ` comme préfixe d'adresse ; la ligne code-postal fournit le reste comme aujourd'hui.
- Pays : après la virgule, accepter tout candidat « Pays » = 1 à 3 mots capitalisés en fin de ligne (ville, Maroc / Casablanca, Maroc), au lieu de la liste fermée — contexte identité uniquement, ligne ≤ 80 caractères.

## 8. Noms longs / particules

`_looks_like_name` : ≤4 mots, tout mot capitalisé, ≤60 car. Élargir borné :

- ≤ 6 mots, ≤ 80 caractères ;
- mots-outils minuscules tolérés s'ils sont dans {de, du, des, van, von, der, den, ter, la, le, bin, ibn} **et** qu'au moins 2 mots sont capitalisés ;
- noms tout-en-majuscules : déjà acceptés (inchangé).

## 9. Photo : préférer portrait première page

- PDF : parmi les candidats valides (≥100px, ≤2Mo, whitelist), trier par (première page d'abord, portrait h≥l ensuite, surface décroissante) au lieu de la seule surface.
- DOCX : quand `document.inline_shapes` expose dimensions, préférer les images portrait ; sinon fallback comportement actuel (plus lourd ≥5Ko).
- Reste inchangé : `.doc` → None, jamais bloquant, silencieux.

## 10. Tests (backend)

1. Téléphone : texte avec plage « 2019 - 2022 » puis « 06 12 34 56 78 » → phone = le vrai numéro ; numéro international `+33…` accepté.
2. Dates : « 01/2020 → 12/2022 » → 2020-01/2022-12 ; « 2020/2022 » → 2020/2022.
3. Alias : « STACK TECHNIQUE » et « HARD SKILLS » directs → skills (sans passer par l'inférence) ; un alias summary et un languages nouveaux.
4. DOCX ordre : document construit avec tableau-sidebar en tête (contact) puis paragraphes corps → le bloc contact précède les expériences dans `extract_blocks`, et parse bout en bout (nom/email en basics).
5. DOCX forme `a:t` simple → texte présent ; tableau d'en-tête → lignes présentes.
6. PDF 3 colonnes : page synthétique 3 bandes → blocs ordonnés gauche/centre/droite sans entrelacement (assert sur l'ordre des marqueurs).
7. Page mixte PDF : texte natif court + image texte → le mot de l'image OCR est présent dans les blocs (skip propre si tesseract absent en CI locale : assertion conditionnelle documentée).
8. Naissance complète : « Né le 14/03/1991 » → `1991-03-14`.
9. Adresse multi-lignes + pays hors liste : « 12 rue X / Bâtiment B / 75011 Paris, Maroc » → address contient les deux lignes, country=Maroc.
10. Noms : « Ludwig van Beethoven » et nom en 5 mots capitalisés → first/last corrects.
11. Photo PDF : portrait petit vs paysage grand → le portrait (première page) gagne.
12. Suites complètes vertes (backend) ; frontend inchangé sauf compatibilité §6 éventuelle.

## 11. Critères d'acceptation

1. Les 11 scénarios de test ci-dessus passent ; les suites backend complètes restent vertes, ruff propre.
2. Aucune régression sur les tests des chantiers précédents (titres possessifs, scission, caps, photo, OCR, text boxes).
3. Rebuild backend (+worker/beat) ; smokes conteneur : DOCX ordre sidebar, PDF 3 colonnes, téléphone réel malgré plage de dates ; `/cv` et `/health` en 200.

## 12. Limites connues (inchangées)

- SmartArt, notes de bas de page/commentaires DOCX, formes imbriquées complexes : non lus.
- PDF >3 colonnes ou colonnes sans gouttière franche : ordre approximatif possible.
- Photo : heuristique (portrait première page) — un logo portrait première page peut toujours gagner.
- Parseur déterministe sans LLM : les mises en forme exotiques restent approximatives (warnings).
