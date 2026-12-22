import { expect, test, type Page } from "@playwright/test";

const session = {
  accessToken: "access-token",
  refreshToken: "refresh-token",
  userId: "u1",
  organizationId: "o1",
  role: "owner",
};

type Letter = {
  id: string;
  title: string;
  recipient_name: string;
  recipient_company: string;
  recipient_address: string;
  job_title: string;
  city: string;
  body: string;
  resume_id: string | null;
  template_key: string;
  accent_color: string;
  font_family: string;
  font_size: number;
  line_spacing: number;
  language: string;
  status: string;
  created_at: string;
  updated_at: string;
};

const letter: Letter = {
  id: "cl1",
  title: "Lettre pour Acme",
  recipient_name: "Mme Martin",
  recipient_company: "Acme",
  recipient_address: "10 rue de la Paix, 75002 Paris",
  job_title: "Data Analyst",
  city: "Lyon",
  body: "Bonjour,\n\nJe vous écris pour le poste.",
  resume_id: "r1",
  template_key: "classic",
  accent_color: "#2563EB",
  font_family: "helvetica",
  font_size: 10,
  line_spacing: 1.15,
  language: "fr",
  status: "draft",
  created_at: "2026-01-01T00:00:00Z",
  updated_at: "2026-01-02T00:00:00Z",
};

const resumeSummary = {
  id: "r1",
  title: "CV Data",
  template_key: "classic",
  accent_color: "#2563EB",
  status: "draft",
  has_photo: false,
  updated_at: "2026-01-02T00:00:00Z",
};

async function mockWorkspace(page: Page) {
  await page.addInitScript((value) => {
    window.localStorage.setItem("sw-session", JSON.stringify(value));
  }, session);
  await page.route("**/api/v1/users/me", (route) =>
    route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        user: {
          id: "u1",
          email: "amina@example.com",
          full_name: "Amina Benali",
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
}

async function mockLetters(
  page: Page,
  options: { initial?: Letter[]; resumes?: unknown[] } = {},
) {
  const letters: Letter[] = options.initial ?? [{ ...letter }];
  const resumes = options.resumes ?? [resumeSummary];

  await page.route("**/api/v1/cv/resumes", (route) =>
    route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify(resumes),
    }),
  );
  await page.route("**/api/v1/cv/cover-letters", (route) => {
    if (route.request().method() === "POST") {
      const payload = route.request().postDataJSON() as Record<string, unknown>;
      const created: Letter = {
        ...letter,
        resume_id: null,
        ...payload,
        id: "cl-new",
        created_at: "2026-01-03T00:00:00Z",
        updated_at: "2026-01-03T00:00:00Z",
      } as Letter;
      letters.unshift(created);
      return route.fulfill({
        status: 201,
        contentType: "application/json",
        body: JSON.stringify(created),
      });
    }
    return route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify(
        letters.map((item) => ({
          id: item.id,
          title: item.title,
          job_title: item.job_title,
          updated_at: item.updated_at,
        })),
      ),
    });
  });
  await page.route("**/api/v1/cv/cover-letters/cl1", (route) => {
    if (route.request().method() === "PATCH") {
      const patch = route.request().postDataJSON() as Record<string, unknown>;
      const current = letters.find((item) => item.id === "cl1") ?? letter;
      const updated = { ...current, ...patch, updated_at: "2026-01-04T00:00:00Z" } as Letter;
      const index = letters.findIndex((item) => item.id === "cl1");
      if (index >= 0) letters[index] = updated;
      return route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify(updated),
      });
    }
    return route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify(letters.find((item) => item.id === "cl1") ?? letter),
    });
  });
  await page.route("**/api/v1/cv/cover-letters/cl-new", (route) => {
    if (route.request().method() === "PATCH") {
      const patch = route.request().postDataJSON() as Record<string, unknown>;
      const index = letters.findIndex((item) => item.id === "cl-new");
      const updated = {
        ...(letters[index] ?? letter),
        ...patch,
        id: "cl-new",
        updated_at: "2026-01-04T00:00:00Z",
      } as Letter;
      if (index >= 0) letters[index] = updated;
      return route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify(updated),
      });
    }
    return route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify(letters.find((item) => item.id === "cl-new") ?? letter),
    });
  });
  return letters;
}

test("empty state creates a letter and autosaves edits", async ({ page }) => {
  await mockWorkspace(page);
  // Aucun CV : la création doit fonctionner (lien CV optionnel).
  await mockLetters(page, { initial: [], resumes: [] });

  await page.goto("/cover-letters");
  await expect(
    page.getByRole("heading", { name: "Lettres de motivation", exact: true }),
  ).toBeVisible();
  await expect(page.getByText("Créez votre première lettre")).toBeVisible();

  await page.getByRole("button", { name: /créer une lettre/i }).click();
  await expect(page.getByLabel("Nom du destinataire")).toBeVisible();
  await expect(page.getByLabel("Titre", { exact: true })).toHaveValue(
    "Lettre de motivation",
  );

  const patchRequest = page.waitForRequest(
    (request) =>
      request.method() === "PATCH" &&
      request.url().includes("/api/v1/cv/cover-letters/cl-new"),
  );
  await page.getByLabel("Nom du destinataire").fill("Mme Dupont");
  await page.getByLabel("Corps de la lettre").fill("Bonjour, je postule…");
  const request = await patchRequest;
  const payload = request.postDataJSON() as {
    recipient_name: string;
    body: string;
    resume_id: string | null;
  };
  expect(payload.recipient_name).toBe("Mme Dupont");
  expect(payload.body).toBe("Bonjour, je postule…");
  expect(payload.resume_id).toBeNull();
  await expect(page.getByText("Enregistré", { exact: true })).toBeVisible();
});

test("editing an existing letter autosaves via PATCH", async ({ page }) => {
  await mockWorkspace(page);
  await mockLetters(page);

  await page.goto("/cover-letters");
  await expect(page.getByLabel("Nom du destinataire")).toHaveValue("Mme Martin");

  const patchRequest = page.waitForRequest(
    (request) =>
      request.method() === "PATCH" &&
      request.url().includes("/api/v1/cv/cover-letters/cl1"),
  );
  await page.getByLabel("Ville").fill("Paris");
  const payload = (await patchRequest).postDataJSON() as { city: string };
  expect(payload.city).toBe("Paris");
  await expect(page.getByText("Enregistré", { exact: true })).toBeVisible();
});

test("PDF export downloads a file", async ({ page }) => {
  await mockWorkspace(page);
  await mockLetters(page);
  await page.route("**/api/v1/cv/cover-letters/cl1/export*", (route) =>
    route.fulfill({
      status: 200,
      contentType: "application/pdf",
      body: Buffer.from("%PDF-1.4 test"),
    }),
  );

  await page.goto("/cover-letters");
  await expect(page.getByLabel("Nom du destinataire")).toHaveValue("Mme Martin");

  const downloadPromise = page.waitForEvent("download");
  await page.getByRole("button", { name: /télécharger \(pdf\)/i }).click();
  const download = await downloadPromise;
  expect(download.suggestedFilename()).toBe("lettre-pour-acme.pdf");
});

test("AI generation fills the body only after explicit confirmation", async ({
  page,
}) => {
  await mockWorkspace(page);
  await mockLetters(page);
  await page.route("**/api/v1/cv/ai/suggest", (route) => {
    const payload = route.request().postDataJSON() as {
      kind: string;
      language: string;
      resume_id?: string;
      context: Record<string, unknown>;
    };
    expect(payload.kind).toBe("cover_letter");
    expect(payload.resume_id).toBe("r1");
    expect(payload.context).toMatchObject({
      recipient_name: "Mme Martin",
      recipient_company: "Acme",
      job_title: "Data Analyst",
    });
    return route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        text: "Madame, je vous écris au sujet du poste…",
        provider: "fake",
        model: "fake-1",
      }),
    });
  });

  await page.goto("/cover-letters");
  await expect(page.getByLabel("Nom du destinataire")).toHaveValue("Mme Martin");
  await page.getByRole("button", { name: /générer avec l'ia/i }).click();

  const dialog = page.getByRole("dialog", { name: /suggestion ia/i });
  await expect(dialog.getByText(/Madame, je vous écris/)).toBeVisible();
  // Jamais d'auto-application : le corps est inchangé avant « Utiliser ».
  await expect(page.getByLabel("Corps de la lettre")).toHaveValue(
    "Bonjour,\n\nJe vous écris pour le poste.",
  );

  await dialog.getByRole("button", { name: "Utiliser", exact: true }).click();
  await expect(page.getByLabel("Corps de la lettre")).toHaveValue(
    "Madame, je vous écris au sujet du poste…",
  );
  await expect(dialog).toBeHidden();
});

test("linking an English resume sends language en in the autosave PATCH", async ({
  page,
}) => {
  await mockWorkspace(page);
  const enSummary = { ...resumeSummary, id: "r-en", title: "English CV" };
  await mockLetters(page, { resumes: [enSummary] });
  // ResumeSummary ne porte pas `language` : la page lit le détail via cvApi.get.
  await page.route("**/api/v1/cv/resumes/r-en", (route) =>
    route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({ ...enSummary, language: "en", title: "English CV" }),
    }),
  );

  await page.goto("/cover-letters");
  await expect(page.getByLabel("Nom du destinataire")).toHaveValue("Mme Martin");

  const patchRequest = page.waitForRequest(
    (request) =>
      request.method() === "PATCH" &&
      request.url().includes("/api/v1/cv/cover-letters/cl1") &&
      (request.postDataJSON() as { language?: string }).language === "en",
  );
  await page.getByLabel("CV lié").selectOption("r-en");
  const payload = (await patchRequest).postDataJSON() as {
    resume_id: string | null;
    language: string;
  };
  expect(payload.resume_id).toBe("r-en");
  expect(payload.language).toBe("en");
  await expect(page.getByText("Enregistré", { exact: true })).toBeVisible();
});

test("AI generation failure (503) shows an inline error and keeps the body", async ({
  page,
}) => {
  await mockWorkspace(page);
  await mockLetters(page);
  await page.route("**/api/v1/cv/ai/suggest", (route) =>
    route.fulfill({
      status: 503,
      contentType: "application/json",
      body: JSON.stringify({
        error: {
          code: "ai_unavailable",
          message: "Le service d'IA est momentanément indisponible.",
        },
      }),
    }),
  );

  await page.goto("/cover-letters");
  await expect(page.getByLabel("Nom du destinataire")).toHaveValue("Mme Martin");
  await page.getByRole("button", { name: /générer avec l'ia/i }).click();

  await expect(
    page.getByText("Le service d'IA est momentanément indisponible."),
  ).toBeVisible();
  await expect(page.getByRole("dialog")).toHaveCount(0);
  await expect(page.getByLabel("Corps de la lettre")).toHaveValue(
    "Bonjour,\n\nJe vous écris pour le poste.",
  );
});
