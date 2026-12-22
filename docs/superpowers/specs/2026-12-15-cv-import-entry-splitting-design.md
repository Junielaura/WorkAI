# Design — Correctifs import : scission des entrées, titre combiné, titres virgule/tiret, caps défensifs, émetteur certif

Date : 2026-12-15
Statut : approuvé par l'utilisateur (2026-12-15, « Oui, les 5 correctifs »), en attente de relecture du spec.
Périmètre : backend uniquement (`cv_import.py`) + tests backend. Aucun commit sans confirmation explicite.

## 1. Contexte et preuves (audit du 2026-12-15)

Audit `explore` + tests empiriques sur CV complet réaliste (Sophie Lambert : 3 expériences, 2 formations, 6 compétences, 3 langues, 2 certifications, intérêts, qualités, projet perso, identité complète) :

- ✅ Identité/contact quasi complets, résumé propre, expériences 3/3, compétences 6/6, langues 3/3, intérêts/qualités OK, projet perso OK, photo OK (chantier précédent).
- ❌ **Formations 1/2** : « Licence Économie — Université Paris Nanterre » fusionne dans l'entrée précédente (devient sa « location », ses dates sont ignorées).
  - Cause racine (`_parse_entries`, cv_import.py) : `_is_new_entry` exige, pour un titre séparé sans date propre, soit des réalisations/description déjà présentes dans l'entrée courante, soit ≥3 morceaux séparés. Une entrée précédente sans bullet (dates seules) ne déclenche pas la scission ; `_looks_like_bare_title` a le même prérequis. La ligne titre suivante est alors rangée comme `location`.
- ❌ **Titre combiné** « FORMATION ET CERTIFICATIONS » → tout en éducation, 0 certification (`certifications` alias combiné mappé education, cv_import.py:213).
- ❌ **Titre d'entrée virgule** « Développeur, Acme, Paris » → titre entier, aucune scission (seuls `— – | ·` et double-espace scindent, `_split_entry_heading`).
- ❌ **Émetteur certification vide** : « PSPO II — Scrum.org » → nom « PSPO II — », issuer `""` (`_parse_certification` ne scinde pas sur `—`).
- ⚠️ **Crash théorique** : expériences/éducation > 20 ou sections custom > 10 dépassent les maxima schéma (`schemas.py:137-144`) sans plafonnage parseur → `ValidationError`, import entier en échec (le parseur fusionne souvent avant, mais le crash reste possible sur CVs très segmentés). Aucun cap ne produit de warning.

Hors périmètre (limites documentées, non corrigées ici) : ordre DOCX paragraphes→tableaux→textes, PDF 3 colonnes, OCR page mixte natif+scanné, jour de naissance tronqué, alias headings exotiques supplémentaires.

## 2. Correctif 1 — Scission des entrées consécutives (`_is_new_entry` / `_looks_like_bare_title`)

- `_is_new_entry` : si l'entrée courante a déjà une `start_date` **et** que la ligne se scinde en ≥2 morceaux par les séparateurs de titre existants (`—–|·`), nouvelle entrée — même sans réalisations/description intermédiaires.
- `_looks_like_bare_title` : relâcher le prérequis « achievements ou description » en « achievements, description **ou start_date déjà posée** » (la ligne suivante datée reste le signal principal).
- Comportement attendu sur le cas prouvé : Master (2013-2015) puis Licence (2010-2013) → 2 entrées éducation distinctes, dates chacune affectées à la bonne entrée.

## 3. Correctif 2 — Titre combiné « Formation et certifications »

- Retirer les alias combinés education (`formation et certifications`, `formations et certifications`) des alias simples.
- Nouveau routage : quand le titre normalisé est l'un de ces deux alias combinés, le bloc est traité comme bloc **mixte** : chaque ligne/entrée est classée individuellement —
  - entrée avec dates et/ou titre contenant un mot-clé diplôme existant → éducation ;
  - sinon → certification.
- Implémentation bornée : le bloc combiné est routé vers une clé interne temporaire, parsé en entrées par `_parse_entries`, chaque entrée classée puis convertie (éducation via le chemin existant ; certification via entrée → nom/émetteur depuis titre/company). Les lignes non-entrées du bloc (puces simples) : classées certification si pas de date, éducation si date présente — à défaut, certification (les diplômes ont presque toujours des dates).
- Les autres titres combinés restent hors périmètre.

## 4. Correctif 3 — Titres d'entrées virgule/tiret (`_split_entry_heading`)

- Ajouter les séparateurs virgule et tiret-hyphen **espacé** (` - `) à la liste de scission existante (`—–|·`, double-espace), avec garde : la scission virgule ne s'applique que si le titre contient ≤3 morceaux et qu'au moins un morceau suivant ressemble à une organisation/lieu (longueur ≤ 60) — en pratique : appliquer la virgule comme séparateur dans l'ordre existant des séparateurs, morceaux combinés : titre = 1er, company = 2e, location = reste joint par virgule.
- « Développeur, Acme, Paris » → Développeur / Acme / Paris. « Développeur - Acme - Paris » → idem via ` - `.
- Ne pas scinder sur les virgules internes aux dates déjà retirées par `_strip_dates` (inchangé).

## 5. Correctif 4 — Caps défensifs + warning

Dans `parse_resume`, avant construction `ResumeContent` :

- `experiences = experiences[:20]`, `education = education[:20]`, `custom_sections = custom_sections[:10]` (les autres caps existants inchangés : achievements 20, skills 50, langues/certifs/intérêts/qualités/custom-items 20, descriptions 5000).
- Si un plafonnage a lieu, warning explicite ajouté : « Import volumineux : seules les N premières entrées de {rubrique} ont été conservées. » (une ligne par rubrique plafonnée).

## 6. Correctif 5 — Émetteur de certification (`_parse_certification`)

- Scinder le nom sur `—` (et `-` espacé si présent) : avant = nom, après = issuer, en réutilisant `_split_entry_heading` quand il produit ≥2 morceaux ; nettoyer les séparateurs résiduels en tête du nom (« PSPO II — » seul ne doit plus arriver).
- Le comportement actuel (année/pSCPO entre parenthèses, URL) est conservé au-delà de la scission.

## 7. Tests (backend, régressions sur les cas prouvés)

1. Deux formations consécutives sans puces (Master 2013-2015 puis Licence 2010-2013) → 2 entrées avec bonnes dates.
2. « FORMATION ET CERTIFICATIONS » : Master daté → éducation ; « PMP — PMI » sans date de diplôme → certification avec issuer PMI.
3. Titres virgule et tiret : « Développeur, Acme, Paris » et « Développeur - Acme - Paris » → titre/company/location corrects.
4. Caps : 25 expériences parsables (entrées datées distinctes) → 20 conservées + warning ; 12 sections custom → 10 + warning. Aucun crash.
5. Certification « PSPO II — Scrum.org » → name `PSPO II`, issuer `Scrum.org`.
6. Suite complète verte (aucune régression sur les 21 tests parseur + extraction + API existants).

## 8. Critères d'acceptation

1. Les 5 cas prouvés de l'audit (§1) produisent le rangement attendu, vérifiés par tests dédiés.
2. Suite backend complète verte + ruff propre ; frontend inchangé (rebuild backend uniquement si déploiement souhaité — le conteneur backend sera rebuildé en fin de chantier avec smoke).
3. Aucun warning nouveau sur les CVs standards (les caps ne se déclenchent que sur overflow réel).

## 9. Limites connues (inchangées)

- Ordre d'extraction DOCX (paragraphes→tableaux→textes), PDF 3 colonnes, page mixte natif+scanné : documentés, hors périmètre.
- Routage exp/éducation heuristique par mots-clés (faux positifs type « Capacity » connus) : inchangé.
- Jour de naissance tronqué à YYYY-MM : inchangé.
