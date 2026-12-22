# Design — Import structuré : redistribution des rubriques + photo automatique

Date : 2026-12-15
Statut : approuvé par l'utilisateur (2026-12-15), en attente de relecture du spec.
Périmètre : backend (`cv_import.py`, `extraction.py`, `router.py`, `schemas.py`) + frontend (`cv/page.tsx`, `lib/cv-api.ts`) + tests. Aucun commit sans confirmation explicite.

## 1. Problème (diagnostic vérifié dans le code)

Lors de l'import, deux défauts :

**a) « Import partiel » et mur de texte dans le panneau « Profil »**

Le parseur (`backend/app/services/cv_import.py`) est déterministe, ligne par ligne :

1. Une ligne ne devient un délimiteur de rubrique que si sa forme normalisée est **exactement** dans le dictionnaire d'alias (`_section_key`, l. 280-295). Les titres réels avec suffixe (« EXPÉRIENCE PROFESSIONNELLE — Développeur chez X », « Mes compétences clés : » sans correspondance exacte, titres fusionnés par l'extraction deux-colonnes) ne matchent pas et sont rangés dans la rubrique courante.
2. « Profil » étant une rubrique tôt dans les CVs, tout ce qui suit les titres non reconnus s'accumule dans `sections["summary"]` — le panneau « Profil » de l'éditeur.
3. Dès qu'**une** rubrique est reconnue (`header_seen`, l. 846), l'inférence heuristique `_infer_content` est sautée pour tout le reste : les CVs mixtes (certains titres reconnus, d'autres non) n'ont aucun rattrapage.
4. L'identité (nom/titre) ne cherche que dans les lignes d'en-tête + rubrique `basics` (l. 793) : un nom tombé dans « Profil » est perdu → warnings « Nom non détecté », « Aucune expérience ni formation détectée ».

**b) Photo jamais récupérée**

L'extraction est texte uniquement : `ExtractedBlock` (extraction.py:15-19) n'a aucun champ image ; PDF via texte PyMuPDF, DOCX via paragraphes python-docx, `.doc` via antiword. L'infrastructure photo existe (stockage `photo_storage_key`, endpoint upload validé 2 Mo / formats image, affichage dans les modèles, upload manuel frontend) mais l'import ne l'alimente jamais.

## 2. Solution — Volet A : rangement des rubriques

Dans `parse_resume` / helpers de `cv_import.py`, sans changer l'API ni les modèles :

1. **Détection de titre par préfixe.** En plus du match exact actuel et du cas `Titre : reste`, une ligne dont la forme normalisée **commence** par un alias suivi d'une frontière de mot (alias le plus long gagnant) est traitée comme titre, à condition que la ligne fasse au plus ~8 mots ou que le reste après l'alias commence par un séparateur (`:`, `—`, `-`, `•`). Le reste de la ligne (texte après l'alias et le séparateur éventuel) devient la première ligne de contenu de la rubrique — même mécanisme que le `remainder` actuel. Les alias custom (« Projets »…) bénéficient du même préfixe.
2. **Redistribution systématique des rubriques vides.** Le gate `header_seen` tout-ou-rien disparaît. Après le découpage par titres :
   - Les lignes restantes de l'en-tête (hors nom/titre/contacts/adresse déjà exploités) **et** les lignes de `sections["summary"]` sont soumises à l'inférence existante (`_infer_content` : lignes compétences/langues par heuristique, puis entrées datées → expériences/formation selon mots-clés diplôme).
   - Résultat appliqué **uniquement aux sections encore vides** : `experiences`, `education`, `skills`, `languages`. Les lignes consommées comme entrées/compétences/langues sont retirées du résumé ; le résumé final = prose restante (comportement actuel de repli conservé pour le surplus non classable).
   - Si une redistribution a eu lieu, le warning existant « Sections non détectées : structuration automatique approximative… » est ajouté.
3. **Secours identité.** Si aucun nom n'est trouvé dans les lignes d'identité, chercher dans les premières lignes de `sections["summary"]` une ligne `_looks_like_name` ; le titre (`headline`) suit la même logique (ligne courte non datée/non méta). Les lignes ainsi consommées sont retirées du résumé.
4. **Inchangés** : extraction contacts par regex sur le texte complet, dates, parsing des entrées, tronquages, warnings existants (nom/email/expériences), structure `ResumeContent`.

## 3. Solution — Volet B : photo automatique

**Backend (`extraction.py`)** — nouvelle fonction best-effort, jamais bloquante pour l'import :

```python
def extract_photo(path: Path, extension: str) -> tuple[bytes, str] | None:
    """(octets, extension d'image) de la photo de profil probable, ou None."""
```

- **PDF** : pour chaque page, `page.get_images(full=True)` ; candidats dont largeur **et** hauteur ≥ 100 px (filtre les icônes/logos minuscules) ; on garde la plus grande surface (l×h) parmi les candidats valides. Octets via `doc.extract_image(xref)` (`image` + `ext`). Les candidats > 2 Mo (limite upload existante `PHOTO_MAX_BYTES`) ou d'extension non admise sont ignorés ; s'il n'en reste aucun, `None` (pas de redimensionnement dans ce chantier).
- **DOCX** : lire les parties `word/media/*` du zip via `document.part.package` (ou `zipfile`) ; extensions image acceptées alignées sur l'upload (`PHOTO_EXTENSIONS`) ; candidats ≥ 5 Ko (filtre les puces décoratives) ; garder le plus lourd. Défensif : tout échec → `None`.
- **`.doc`** : antiword ne lit pas les images → toujours `None` (limite assumée, documentée).
- Toute exception dans l'extraction photo est avalée → `None` ; l'import texte ne doit jamais échouer à cause de la photo.

**API** : `ImportResult` (schemas.py:224) gagne `photo_base64: str | None = None` et `photo_extension: str | None = None`. L'endpoint `POST /cv/import` (router.py:207-227) attache le résultat de `extract_photo(post-traitement best-effort)` après `parse_resume`. Le fichier temporaire est toujours supprimé comme aujourd'hui.

**Frontend** :

- `CvImportResult` (cv-api.ts:144) gagne les deux champs optionnels.
- L'assistant d'import conserve la photo dans l'état (`parsedPhoto: { base64, extension } | null`, posée par `startExtraction`, effacée par `resetImportWizard`).
- Écran de revue : si une photo est présente, vignette « Photo détectée » (aperçu `<img>` depuis une data URL construite depuis base64) au-dessus du formulaire.
- `generateImport` : après création ou remplacement réussis, si `parsedPhoto` est présent, décoder le base64 en `File` (`photo.<ext>`) et appeler l'endpoint d'upload existant (`uploadResumePhoto(resumeId, file)`) ; sur succès, resynchroniser `resume`/`photoVersion` comme `handlePhoto` le fait aujourd'hui. Échec d'upload photo = **silencieux** (l'import de contenu reste valide ; l'utilisateur pourra ajouter la photo manuellement à l'étape Design). Le panneau final « done » s'affiche comme aujourd'hui.

**Inchangé** : validation upload serveur (2 Mo, sniffing image), affichage photo dans les modèles (`supports_photo`), étape Design manuelle.

## 4. Tests

**Backend (pytest)** :

- Parseur — titre préfixe : un CV dont les titres sont « EXPÉRIENCE PROFESSIONNELLE - Développeur … » / « MES COMPÉTENCES : … » produit expériences et compétences rangées (pas tout dans summary).
- Parseur — CV mixte : un seul titre reconnu (« Profil ») + expériences datées sans titre reconnu → redistribution remplit expériences, summary = prose restante, warning de structuration présent.
- Parseur — identité dans le résumé : nom/titre en tête de la section Profil sans en-tête → basics.first_name/last_name/headline remplis, lignes retirées du résumé.
- Tests existants `test_cv_import.py` : verts (ajustements seulement si un cas codifie l'ancien comportement défectueux — à signaler).
- Photo PDF : PDF généré en test (PyMuPDF `insert_image` une image ≥ 100×100) → `extract_photo` retourne les octets ; PDF sans image → `None` ; petite icône seule → `None`.
- Photo DOCX : DOCX généré (python-docx `add_picture` une image ≥ 5 Ko) → octets retournés.
- API : `POST /cv/import` sur le PDF généré inclut `photo_base64` non vide ; sur un PDF texte seul, `photo_base64` est `null` et l'import réussit toujours.

**Frontend (e2e)** :

- Mock d'import renvoyant une photo (petite image base64 valide) : après génération, l'appel d'upload photo est observé (`waitForRequest` sur `POST …/photo`), l'écran de revue montre la vignette « Photo détectée ».
- Mock sans photo : génération inchangée, aucun appel upload photo.
- Suites complètes : typecheck, lint, vitest 5/5, e2e cv (14 existants + nouveaux), rebuild Docker frontend (+backend si le backend change — il change : rebuild des deux), `/cv` 200.

## 5. Critères d'acceptation

1. Un CV aux titres « décorés » (préfixe + reste sur la même ligne) se range dans les bonnes rubriques ; le panneau « Profil » ne contient que l'accroche.
2. Un CV au format mixte (un titre reconnu, le reste non) voit ses expériences/compétences/langues redistribuées depuis le résumé, avec le warning de structuration.
3. Nom et titre professionnel sont retrouvés même quand l'extraction les a placés dans la section Profil.
4. Importer un PDF/DOCX avec photo de profil : la vignette s'affiche à la revue, et le CV généré a sa photo (`has_photo`) sans action manuelle ; les modèles avec photo l'affichent.
5. Sans photo détectable (ou `.doc`), l'import reste inchangé et réussi.
6. Toutes les suites passent ; `/cv` répond en 200 après rebuild.

## 6. Limites connues

- `.doc` (binaire Word legacy) : aucune photo extractible via antiword — import texte seul, comme aujourd'hui.
- PDF dont la photo est un aplats vectoriel ou une image < 100×100 : non détectée (filtre anti-icônes assumé).
- Photo > 2 Mo dans le fichier source : ignorée (limite d'upload existante ; pas de transcodage dans ce chantier).
- La redistribution reste heuristique et déterministe (pas de LLM) : le warning « structuration automatique approximative » signale les cas incertains, et l'écran de revue permet de corriger l'identité avant génération.
