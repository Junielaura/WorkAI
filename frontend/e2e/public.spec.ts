import { expect, test } from "@playwright/test";

test("login page exposes the authentication form", async ({ page }) => {
  await page.goto("/login");
  await expect(page.getByRole("heading", { name: /connexion/i })).toBeVisible();
  await expect(page.getByLabel(/adresse e-mail/i)).toBeVisible();
  await expect(page.locator("#password")).toBeVisible();
});

test("pricing page renders offers or a clear availability state", async ({ page }) => {
  await page.goto("/pricing");
  await expect(
    page.getByRole("heading", { name: /choisissez votre rythme/i }),
  ).toBeVisible();
});
