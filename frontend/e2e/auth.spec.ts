import { expect, test } from "@playwright/test";

const loginResponse = {
  user_id: "u1",
  organization_id: "o1",
  role: "owner",
  access_token: "access-token",
  refresh_token: "refresh-token",
  token_type: "bearer",
  expires_in: 1800,
};

test("login password can be toggled visible and hidden", async ({ page }) => {
  await page.goto("/login");
  const input = page.locator("#password");
  await expect(input).toHaveAttribute("type", "password");

  await page.getByRole("button", { name: /afficher le mot de passe/i }).click();
  await expect(input).toHaveAttribute("type", "text");

  await page.getByRole("button", { name: /masquer le mot de passe/i }).click();
  await expect(input).toHaveAttribute("type", "password");
});

test("register password can be toggled visible", async ({ page }) => {
  await page.goto("/register");
  const input = page.locator("#password");
  await expect(input).toHaveAttribute("type", "password");

  await page.getByRole("button", { name: /afficher le mot de passe/i }).click();
  await expect(input).toHaveAttribute("type", "text");
});

test("invalid credentials show a clear error", async ({ page }) => {
  await page.route("**/api/v1/auth/login", (route) =>
    route.fulfill({
      status: 401,
      contentType: "application/json",
      body: JSON.stringify({ error: { code: "unauthorized", message: "bad credentials" } }),
    }),
  );

  await page.goto("/login");
  await page.fill("#email", "user@example.com");
  await page.fill("#password", "wrong-password");
  await page.getByRole("button", { name: /se connecter/i }).click();

  await expect(page.getByText("Identifiants invalides.")).toBeVisible();
});

test("successful login redirects to the dashboard", async ({ page }) => {
  await page.route("**/api/v1/auth/login", (route) =>
    route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify(loginResponse),
    }),
  );
  await page.route("**/api/v1/users/me", (route) =>
    route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        user: {
          id: "u1",
          email: "user@example.com",
          full_name: "Test User",
          is_active: true,
          is_superuser: false,
          created_at: "2026-01-01T00:00:00Z",
        },
        memberships: [],
      }),
    }),
  );
  await page.route("**/api/v1/organizations", (route) =>
    route.fulfill({ status: 200, contentType: "application/json", body: "[]" }),
  );

  await page.goto("/login");
  await page.fill("#email", "user@example.com");
  await page.fill("#password", "Password123!");
  await page.getByRole("button", { name: /se connecter/i }).click();

  await page.waitForURL("**/dashboard");
  expect(page.url()).toContain("/dashboard");
});

const settingsSession = {
  accessToken: "access-token",
  refreshToken: "refresh-token",
  userId: "u1",
  organizationId: "o1",
  role: "reader",
};

const settingsOrganization = {
  id: "o1",
  name: "Acme",
  slug: "acme",
  status: "active",
  created_at: "2026-01-01T00:00:00Z",
};

async function openSettings(page: import("@playwright/test").Page) {
  await page.addInitScript((session) => {
    window.localStorage.setItem("sw-session", JSON.stringify(session));
  }, settingsSession);
  await page.route("**/api/v1/organizations/current", (route) =>
    route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify(settingsOrganization),
    }),
  );
  await page.route("**/api/v1/organizations", (route) =>
    route.fulfill({ status: 200, contentType: "application/json", body: "[]" }),
  );
  await page.goto("/settings");
}

test("profile can view, add then edit personal information", async ({ page }) => {
  let profile = {
    id: "u1",
    email: "user@example.com",
    full_name: null as string | null,
    is_active: true,
    is_superuser: false,
    created_at: "2026-01-01T00:00:00Z",
  };
  await page.route("**/api/v1/users/me", (route) => {
    if (route.request().method() === "PATCH") {
      const payload = route.request().postDataJSON() as {
        full_name?: string | null;
        email?: string;
      };
      profile = {
        ...profile,
        full_name: payload.full_name?.trim() || null,
        email: payload.email?.trim().toLowerCase() ?? profile.email,
      };
    }
    return route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({ user: profile, memberships: [] }),
    });
  });
  await openSettings(page);

  await expect(page.getByText("Non renseigné")).toBeVisible();
  await page.getByRole("button", { name: "Modifier le profil" }).click();
  await page.getByLabel("Nom complet").fill("Amina Benali");
  await page.getByLabel("E-mail du compte").fill("amina@example.com");
  await page.getByRole("button", { name: "Enregistrer" }).click();

  const main = page.locator("#main-content");
  await expect(page.getByText("Profil mis à jour.")).toBeVisible();
  await expect(main.getByText("Amina Benali")).toBeVisible();
  await expect(main.getByText("amina@example.com")).toBeVisible();

  await page.getByRole("button", { name: "Modifier le profil" }).click();
  await page.getByLabel("Nom complet").fill("Amina B.");
  await page.getByRole("button", { name: "Enregistrer" }).click();
  await expect(main.getByText("Amina B.", { exact: true })).toBeVisible();
});

test("profile shows email conflict when updating personal information", async ({ page }) => {
  await page.route("**/api/v1/users/me", (route) => {
    if (route.request().method() === "PATCH") {
      return route.fulfill({
        status: 409,
        contentType: "application/json",
        body: JSON.stringify({
          error: { code: "conflict", message: "Email is already in use" },
        }),
      });
    }
    return route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        user: {
          id: "u1",
          email: "user@example.com",
          full_name: "Test User",
          is_active: true,
          is_superuser: false,
          created_at: "2026-01-01T00:00:00Z",
        },
        memberships: [],
      }),
    });
  });
  await openSettings(page);

  await page.getByRole("button", { name: "Modifier le profil" }).click();
  await page.getByLabel("E-mail du compte").fill("taken@example.com");
  await page.getByRole("button", { name: "Enregistrer" }).click();

  await expect(page.getByText("Cette adresse e-mail est déjà utilisée.")).toBeVisible();
});

test("user can log out from settings", async ({ page }) => {
  let logoutPayload: unknown = null;
  await page.route("**/api/v1/users/me", (route) =>
    route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        user: {
          id: "u1",
          email: "user@example.com",
          full_name: "Test User",
          is_active: true,
          is_superuser: false,
          created_at: "2026-01-01T00:00:00Z",
        },
        memberships: [],
      }),
    }),
  );
  await page.route("**/api/v1/auth/logout", (route) => {
    logoutPayload = route.request().postDataJSON();
    return route.fulfill({ status: 204 });
  });
  await openSettings(page);

  await page.getByRole("button", { name: "Déconnexion" }).click();
  await page.waitForURL("**/login");
  expect(logoutPayload).toEqual({ refresh_token: "refresh-token" });
  expect(
    await page.evaluate(() => window.localStorage.getItem("sw-session")),
  ).toBeNull();
});

test("header profile menu can view, edit personal information and log out", async ({ page }) => {
  let profile: {
    id: string;
    email: string;
    full_name: string | null;
    is_active: boolean;
    is_superuser: boolean;
    created_at: string;
  } = {
    id: "u1",
    email: "user@example.com",
    full_name: "Test User",
    is_active: true,
    is_superuser: false,
    created_at: "2026-01-01T00:00:00Z",
  };
  let logoutPayload: unknown = null;
  await page.route("**/api/v1/users/me", (route) => {
    if (route.request().method() === "PATCH") {
      const payload = route.request().postDataJSON() as {
        full_name?: string | null;
        email?: string;
      };
      profile = {
        ...profile,
        full_name: payload.full_name?.trim() || null,
        email: payload.email?.trim().toLowerCase() ?? profile.email,
      };
    }
    return route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({ user: profile, memberships: [] }),
    });
  });
  await page.route("**/api/v1/auth/logout", (route) => {
    logoutPayload = route.request().postDataJSON();
    return route.fulfill({ status: 204 });
  });
  await openSettings(page);

  const banner = page.getByRole("banner");
  await banner.getByRole("button", { name: "Ouvrir le menu du profil" }).click();
  const dialog = page.getByRole("dialog", { name: "Profil utilisateur" });
  await expect(dialog.getByText("Test User")).toBeVisible();
  await expect(dialog.getByText("user@example.com")).toBeVisible();

  await dialog.getByRole("button", { name: "Modifier le profil" }).click();
  await dialog.getByLabel("Nom complet").fill("Amina Benali");
  await dialog.getByLabel("E-mail du compte").fill("amina@example.com");
  await dialog.getByRole("button", { name: "Enregistrer" }).click();

  await expect(dialog.getByText("Profil mis à jour.")).toBeVisible();
  await expect(dialog.getByText("Amina Benali")).toBeVisible();
  await expect(
    banner.getByRole("button", { name: "Ouvrir le menu du profil" }),
  ).toContainText("Amina Benali");

  await dialog.getByRole("button", { name: "Déconnexion" }).click();
  await page.waitForURL("**/login");
  expect(logoutPayload).toEqual({ refresh_token: "refresh-token" });
  expect(await page.evaluate(() => window.localStorage.getItem("sw-session"))).toBeNull();
});
