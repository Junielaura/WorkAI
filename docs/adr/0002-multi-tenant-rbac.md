# ADR 0002 — Isolation multi-tenant et RBAC côté serveur

- **Statut :** accepté
- **Date :** 2026-12-10

## Contexte

Chaque organisation doit être isolée : un utilisateur ne peut lire ou modifier que les
ressources des organisations auxquelles il appartient, avec des droits dépendant de son rôle.
Les contrôles côté client sont insuffisants et ne constituent pas une frontière de sécurité.

## Décision

1. **Contexte d'organisation explicite.** Toute requête authentifiée peut porter l'en-tête
   `X-Organization-Id`. S'il est absent et que l'utilisateur a plusieurs organisations, l'API
   répond `400` (erreur `app_error`) plutôt que de deviner ; s'il désigne une organisation dont
   l'utilisateur n'est pas membre, l'API répond `403`.
2. **Dépendance `get_org_context`.** Elle valide l'appartenance, charge l'organisation et la
   membership, puis expose un `OrgContext` (utilisateur, organisation, rôle, session DB).
3. **Permissions déclaratives.** Rôles `owner`, `admin`, `collaborator`, `validator`, `reader`
   et matrice `ROLE_PERMISSIONS`. Les routes déclarent `require_permission(Permission.X)` ;
   l'application des droits est systématique avant le service métier.
4. **Jetons.** Access token JWT court ; refresh token opaque rotatif stocké **haché** (SHA-256)
   en base, révocable à la déconnexion.
5. **Mots de passe.** Hachage Argon2 via `pwdlib`.

## Conséquences

- Le frontend envoie l'organisation active dans `X-Organization-Id` ; le sélecteur d'organisation
  met à jour ce contexte.
- Toute nouvelle route sensible doit dépendre d'une permission, jamais uniquement de
  l'authentification.
- Les requêtes SQL de lecture/écriture doivent filtrer par `organization_id` (revue de code
  obligatoire sur ce point).
- Les tests vérifient l'isolation inter-organisation et les refus de permission.
