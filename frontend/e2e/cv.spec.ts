import { expect, test, type Page } from "@playwright/test";

const tinyPngBase64 =
  "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8Xw8AAwMCAO+ip1sAAAAASUVORK5CYII=";

const session = {
  accessToken: "access-token",
  refreshToken: "refresh-token",
  userId: "u1",
  organizationId: "o1",
  role: "owner",
};

const basics = {
  first_name: "Amina",
  last_name: "Benali",
  headline: "Data Analyst",
  email: "amina@example.com",
  phone: "+33 6 12 34 56 78",
  address: "",
  city: "Paris",
  region: "",
  departement: "",
  country: "France",
  linkedin_url: "",
  website: "",
  birth_date: null,
  birth_place: "",
  nationality: "",
  driving_license: "",
  marital_status: "",
};

const content = {
  basics,
  summary: "Analyste data orientée produit.",
  experiences: [
    {
      title: "Data Analyst",
      company: "Acme",
      location: "Paris",
      start_date: "2020-01",
      end_date: null,
      current: true,
      description: "",
      achievements: ["Dashboards produit"],
    },
  ],
  education: [],
  skills: [{ name: "SQL", level: 4, category: "" }],
  languages: [{ name: "Français", level: "C1" }],
  certifications: [],
  interests: [],
  custom_sections: [],
  qualities: ["Rigoureuse"],
  section_order: [],
  hidden_sections: [],
};

const resume = {
  id: "r1",
  title: "CV Data",
  template_key: "classic",
  accent_color: "#2563EB",
  font_family: "helvetica",
  font_size: 10,
  line_spacing: 1.15,
  language: "fr",
  status: "draft",
  has_photo: false,
  content,
  created_at: "2026-01-01T00:00:00Z",
  updated_at: "2026-01-02T00:00:00Z",
};

const summary = {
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

async function mockResume(page: Page) {
  await page.route("**/api/v1/cv/resumes", (route) => {
    if (route.request().method() === "POST") {
      const payload = route.request().postDataJSON() as Record<string, unknown>;
      return route.fulfill({
        status: 201,
        contentType: "application/json",
        body: JSON.stringify({
          ...resume,
          id: "r2",
          title: payload.title ?? "Mon CV",
          content: payload.content ?? resume.content,
        }),
      });
    }
    return route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify([summary]),
    });
  });
  await page.route("**/api/v1/cv/resumes/r1", (route) => {
    if (route.request().method() === "PATCH") {
      const patch = route.request().postDataJSON() as Record<string, unknown>;
      return route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          ...resume,
          ...patch,
          status: "complete",
          updated_at: "2026-01-03T00:00:00Z",
        }),
      });
    }
    return route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify(resume),
    });
  });
}

test("CV editor loads the resume and autosaves edits", async ({ page }) => {
  await mockWorkspace(page);
  await mockResume(page);

  await page.goto("/cv");
  await expect(page.getByRole("heading", { name: "Mon CV", exact: true })).toBeVisible();
  await expect(page.getByText("CV Data", { exact: true }).first()).toBeVisible();

  const preview = page.getByRole("article", { name: /aperçu du cv/i });
  await expect(preview.getByText("Amina Benali")).toBeVisible();

  const patchRequest = page.waitForRequest(
    (request) => request.method() === "PATCH" && request.url().includes("/api/v1/cv/resumes/r1"),
  );
  await page.getByLabel("Prénom").fill("Sofia");
  const request = await patchRequest;
  const payload = request.postDataJSON() as {
    content: { basics: { first_name: string } };
  };
  expect(payload.content.basics.first_name).toBe("Sofia");
  await expect(preview.getByText("Sofia Benali")).toBeVisible();
  await expect(page.getByText("Enregistré", { exact: true })).toBeVisible();
});

test("skill level can be cleared with the Aucun option", async ({ page }) => {
  await mockWorkspace(page);
  await mockResume(page);

  await page.goto("/cv");
  await page.getByRole("button", { name: /^3\. Expériences$/ }).click();
  const preview = page.getByRole("article", { name: /aperçu du cv/i });
  await expect(preview.getByLabel("Niveau 4/5")).toBeVisible();

  const level = page.getByLabel("Niveau de la compétence");
  await expect(level.locator('option[value=""]')).toHaveText("Aucun");

  const patchRequest = page.waitForRequest(
    (request) => request.method() === "PATCH" && request.url().includes("/api/v1/cv/resumes/r1"),
  );
  await level.selectOption("");
  const payload = (await patchRequest).postDataJSON() as {
    content: { skills: Array<{ level: number | null }> };
  };

  expect(payload.content.skills[0].level).toBeNull();
  await expect(preview.getByLabel(/^Niveau \d\/5$/)).toHaveCount(0);
  await expect(preview.getByText("SQL", { exact: true })).toBeVisible();
});

test("creating a new CV adds it to the list", async ({ page }) => {
  await mockWorkspace(page);
  await mockResume(page);

  await page.goto("/cv");
  await page.getByRole("button", { name: /nouveau cv/i }).click();

  await expect(
    page.getByText("Nouveau CV créé. Choisissez un modèle pour commencer."),
  ).toBeVisible();
  await expect(page.getByText("2 document(s)")).toBeVisible();
});

test("creating a CV from a job example adds it to the list", async ({ page }) => {
  await mockWorkspace(page);
  await mockResume(page);
  await page.goto("/cv");
  await page.getByRole("button", { name: /exemples/i }).first().click();
  await page.getByRole("button", { name: /utiliser cet exemple/i }).first().click();
  await expect(page.getByText("2 document(s)")).toBeVisible();
});

test("LinkedIn import explains the guided PDF path", async ({ page }) => {
  await mockWorkspace(page);
  await mockResume(page);
  await page.route("**/api/v1/cv/import/linkedin", (route) =>
    route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        mode: "pdf_required",
        instructions:
          "Ouvrez votre profil LinkedIn puis « Enregistrer au format PDF », et importez ce PDF.",
      }),
    }),
  );

  await page.goto("/cv");
  await page.getByRole("button", { name: "Importer", exact: true }).click();
  await page.getByLabel("URL du profil LinkedIn").fill("https://www.linkedin.com/in/amina");
  await page.getByRole("button", { name: /continuer/i }).click();

  await expect(page.getByText(/enregistrer au format pdf/i)).toBeVisible();
});

test("PDF export downloads a file", async ({ page }) => {
  await mockWorkspace(page);
  await mockResume(page);
  await page.route("**/api/v1/cv/resumes/r1/export*", (route) =>
    route.fulfill({
      status: 200,
      contentType: "application/pdf",
      body: Buffer.from("%PDF-1.4 test"),
    }),
  );

  await page.goto("/cv");
  await expect(page.getByText("CV Data", { exact: true }).first()).toBeVisible();

  await page.getByRole("button", { name: /^5\. Télécharger$/ }).click();
  const downloadPromise = page.waitForEvent("download");
  await page.getByRole("button", { name: /télécharger \(pdf\)/i }).click();
  const download = await downloadPromise;
  expect(download.suggestedFilename()).toBe("cv-data_cv.pdf");
});


test("CV preview reflects personal details, language and typography", async ({ page }) => {
  await mockWorkspace(page);
  await mockResume(page);

  await page.goto("/cv");
  await expect(page.getByText("CV Data", { exact: true }).first()).toBeVisible();

  const preview = page.getByRole("article", { name: /aperçu du cv/i });
  await page.getByRole("button", { name: "Ajouter Situation matrimoniale" }).click();
  await page
    .getByRole("textbox", { name: "Situation matrimoniale", exact: true })
    .fill("Mariée");
  await expect(preview.getByText(/Mariée/)).toBeVisible();

  await page.getByRole("button", { name: /^4\. Design$/ }).click();
  await page.getByLabel("Langue", { exact: true }).selectOption("en");
  await expect(preview.getByText("Profile", { exact: true })).toBeVisible();
  await expect(preview.getByText("Experience", { exact: true })).toBeVisible();

  const patchRequest = page.waitForRequest(
    (request) => request.method() === "PATCH" && request.url().includes("/api/v1/cv/resumes/r1"),
  );
  await page.getByLabel("Taille du texte", { exact: true }).selectOption("12");
  await page.getByLabel("Interligne", { exact: true }).selectOption("1.5");
  const request = await patchRequest;
  const payload = request.postDataJSON() as {
    language: string;
    font_size: number;
    line_spacing: number;
  };
  expect(payload.language).toBe("en");
  expect(payload.font_size).toBe(12);
  expect(payload.line_spacing).toBe(1.5);
  await expect(preview).toHaveCSS("font-size", "16px");
});

test("optional personal fields can be added and removed with chips", async ({ page }) => {
  await mockWorkspace(page);
  await mockResume(page);

  await page.goto("/cv");
  const preview = page.getByRole("article", { name: /aperçu du cv/i });
  await expect(preview.getByText("Amina Benali")).toBeVisible();

  await expect(
    page.getByRole("textbox", { name: "Ville", exact: true }),
  ).toHaveValue("Paris");
  await expect(page.getByRole("button", { name: "Ajouter Ville" })).toHaveCount(0);
  await expect(
    page.getByRole("textbox", { name: "Site web", exact: true }),
  ).toHaveCount(0);

  await page.getByRole("button", { name: "Ajouter Site web" }).click();
  const websiteInput = page.getByRole("textbox", { name: "Site web", exact: true });
  await expect(websiteInput).toBeFocused();

  let patchRequest = page.waitForRequest(
    (request) => request.method() === "PATCH" && request.url().includes("/api/v1/cv/resumes/r1"),
  );
  await websiteInput.fill("amina.dev");
  let payload = (await patchRequest).postDataJSON() as {
    content: { basics: { website?: string; birth_place?: string; departement?: string; region?: string } };
  };
  expect(payload.content.basics.website).toBe("amina.dev");
  await expect(preview.getByText("amina.dev")).toBeVisible();

  patchRequest = page.waitForRequest(
    (request) => request.method() === "PATCH" && request.url().includes("/api/v1/cv/resumes/r1"),
  );
  await page.getByRole("button", { name: "Retirer Site web" }).click();
  payload = (await patchRequest).postDataJSON() as {
    content: { basics: { website?: string; birth_place?: string; departement?: string; region?: string } };
  };
  expect(payload.content.basics.website).toBe("");
  await expect(
    page.getByRole("textbox", { name: "Site web", exact: true }),
  ).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Ajouter Site web" })).toBeVisible();
  await expect(preview.getByText("amina.dev")).toHaveCount(0);

  await page.getByRole("button", { name: "Ajouter Lieu de naissance" }).click();
  const birthPlaceInput = page.getByRole("textbox", {
    name: "Lieu de naissance",
    exact: true,
  });
  await expect(birthPlaceInput).toBeFocused();
  patchRequest = page.waitForRequest(
    (request) => request.method() === "PATCH" && request.url().includes("/api/v1/cv/resumes/r1"),
  );
  await birthPlaceInput.fill("Yonne");
  payload = (await patchRequest).postDataJSON() as {
    content: { basics: { website?: string; birth_place?: string; departement?: string; region?: string } };
  };
  expect(payload.content.basics.birth_place).toBe("Yonne");
  await expect(preview.getByText("Né(e) à Yonne")).toBeVisible();

  await page.getByRole("button", { name: "Ajouter Département" }).click();
  const departmentInput = page.getByRole("textbox", { name: "Département", exact: true });
  await expect(departmentInput).toBeFocused();
  patchRequest = page.waitForRequest(
    (request) => request.method() === "PATCH" && request.url().includes("/api/v1/cv/resumes/r1"),
  );
  await departmentInput.fill("Rhône");
  payload = (await patchRequest).postDataJSON() as {
    content: { basics: { departement?: string; region?: string } };
  };
  expect(payload.content.basics.departement).toBe("Rhône");
  await expect(preview.getByText(/Paris, Rhône, France/)).toBeVisible();

  await page.getByRole("button", { name: "Ajouter Région" }).click();
  const regionInput = page.getByRole("textbox", { name: "Région", exact: true });
  await expect(regionInput).toBeFocused();
  patchRequest = page.waitForRequest(
    (request) => request.method() === "PATCH" && request.url().includes("/api/v1/cv/resumes/r1"),
  );
  await regionInput.fill("Auvergne-Rhône-Alpes");
  payload = (await patchRequest).postDataJSON() as {
    content: { basics: { departement?: string; region?: string } };
  };
  expect(payload.content.basics.region).toBe("Auvergne-Rhône-Alpes");
  await expect(
    preview.getByText("Paris, Rhône, Auvergne-Rhône-Alpes, France"),
  ).toBeVisible();
});

test("appearance panel shows all 12 templates grouped by family", async ({ page }) => {
  await mockWorkspace(page);
  await mockResume(page);

  await page.goto("/cv");
  await expect(page.getByText("CV Data", { exact: true }).first()).toBeVisible();

  await page.getByRole("button", { name: /^1\. Modèle$/ }).click();

  for (const family of ["Classiques", "Colonnes latérales", "Bandeaux", "Chronologies"]) {
    await expect(page.getByText(new RegExp(family))).toBeVisible();
  }
  for (const name of [
    "Classique", "Professionnel", "Simple", "Élégante", "Luxe",
    "Vertical", "Circulaire", "Metro", "Horizontal", "Moderne", "Informel", "Chrono",
  ]) {
    await expect(page.getByRole("button", { name: `Modèle ${name}` })).toBeVisible();
  }

  const patchRequest = page.waitForRequest(
    (request) => request.method() === "PATCH" && request.url().includes("/api/v1/cv/resumes/r1"),
  );
  await page.getByRole("button", { name: "Modèle Chrono" }).click();
  const request = await patchRequest;
  const payload = request.postDataJSON() as { template_key: string; font_family: string };
  expect(payload.template_key).toBe("chrono");
  expect(payload.font_family).toBe("calibri");
});

test("start/end dates can be picked by year (and optionally month)", async ({ page }) => {
  await mockWorkspace(page);
  await mockResume(page);

  await page.goto("/cv");
  await expect(page.getByText("CV Data", { exact: true }).first()).toBeVisible();

  await page.getByRole("button", { name: /^3\. Expériences$/ }).click();

  const preview = page.getByRole("article", { name: /aperçu du cv/i });
  await expect(preview.getByText(/01\/2020/)).toBeVisible();

  // Clear the month first, then pick a year only: stored as "2019"
  await page.getByLabel("Début — mois", { exact: true }).selectOption("");
  let patchRequest = page.waitForRequest(
    (request) => request.method() === "PATCH" && request.url().includes("/api/v1/cv/resumes/r1"),
  );
  await page.getByLabel("Début — année", { exact: true }).selectOption("2019");
  let payload = (await patchRequest).postDataJSON() as {
    content: { experiences: { start_date: string | null }[] };
  };
  expect(payload.content.experiences[0].start_date).toBe("2019");
  await expect(preview.getByText(/2019 — Aujourd'hui/)).toBeVisible();

  // Then add a month: stored as "2019-03"
  patchRequest = page.waitForRequest(
    (request) => request.method() === "PATCH" && request.url().includes("/api/v1/cv/resumes/r1"),
  );
  await page.getByLabel("Début — mois", { exact: true }).selectOption("03");
  payload = (await patchRequest).postDataJSON() as {
    content: { experiences: { start_date: string | null }[] };
  };
  expect(payload.content.experiences[0].start_date).toBe("2019-03");
  await expect(preview.getByText(/03\/2019/)).toBeVisible();

  // Birth date uses the same year picker
  await page.getByRole("button", { name: /^2\. Informations$/ }).click();
  await page.getByLabel("Date de naissance — année", { exact: true }).selectOption("1990");
  await expect(preview.getByText(/1990/)).toBeVisible();
});

test("imported CV content is shown in the preview, including custom sections", async ({ page }) => {
  await mockWorkspace(page);
  await mockResume(page);
  await page.route("**/api/v1/cv/import", (route) =>
    route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        content: {
          ...content,
          experiences: [
            ...content.experiences,
            {
              title: "Product Manager",
              company: "Beta",
              location: "Lyon",
              start_date: "2017-01",
              end_date: "2019-08",
              current: false,
              description: "",
              achievements: ["Analysé les données"],
            },
          ],
          qualities: ["Rigoureux", "Autonome"],
          custom_sections: [
            {
              title: "Projets",
              items: [
                { title: "Refonte plateforme", subtitle: "Acme", date: "2024", description: "Migration cloud" },
              ],
            },
          ],
        },
        warnings: [],
      }),
    }),
  );

  await page.goto("/cv");
  await expect(page.getByText("CV Data", { exact: true }).first()).toBeVisible();
  await page.getByRole("button", { name: "Importer", exact: true }).click();
  await page.getByLabel("Fichier CV à importer").setInputFiles({
    name: "cv.pdf",
    mimeType: "application/pdf",
    buffer: Buffer.from("%PDF-1.4 import"),
  });

  await expect(page.getByText("Vérifiez les informations extraites")).toBeVisible();
  await page.getByRole("button", { name: "Remplacer le CV courant" }).click();
  await expect(page.getByText("Votre CV a été généré.")).toBeVisible();
  await page.getByRole("button", { name: "Modifier dans l'éditeur" }).click();

  await expect(
    page.getByRole("button", { name: /^2\. Informations$/ }),
  ).toHaveAttribute("aria-current", "step");

  const preview = page.getByRole("article", { name: /aperçu du cv/i });
  await expect(preview.getByText("Analysé les données")).toBeVisible();
  await expect(preview.getByText("Projets", { exact: true })).toBeVisible();
  await expect(preview.getByText("Refonte plateforme")).toBeVisible();
  await expect(preview.getByText("Migration cloud")).toBeVisible();
  await expect(preview.getByText("Qualités", { exact: true })).toBeVisible();
  await expect(preview.getByText("Autonome")).toBeVisible();
});

test("import review asks to replace or create after correcting extracted data", async ({ page }) => {
  await mockWorkspace(page);
  await mockResume(page);
  await page.route("**/api/v1/cv/import", (route) =>
    route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({ content, warnings: [] }),
    }),
  );

  await page.goto("/cv");
  await expect(page.getByText("CV Data", { exact: true }).first()).toBeVisible();
  await page.getByRole("button", { name: "Importer", exact: true }).click();

  const fileInput = page.getByLabel("Fichier CV à importer");
  const docFile = {
    name: "cv.doc",
    mimeType: "application/msword",
    buffer: Buffer.from("legacy word"),
  };

  await fileInput.setInputFiles(docFile);
  await expect(page.getByText("Vérifiez les informations extraites")).toBeVisible();
  await expect(page.getByLabel("Prénom").first()).toHaveValue("Amina");
  // Aperçu décoratif de la revue : le nom extrait y figure en <h1>, en plus de
  // celui de l'aperçu éditeur resté en arrière-plan.
  await expect(page.locator("h1", { hasText: "Amina Benali" })).toHaveCount(2);
  await expect(page.getByRole("button", { name: "Remplacer le CV courant" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Créer un nouveau CV" })).toBeVisible();

  await page.getByRole("button", { name: "Annuler" }).click();
  await expect(page.getByText("Vérifiez les informations extraites")).toBeHidden();

  await fileInput.setInputFiles(docFile);
  await expect(page.getByText("Vérifiez les informations extraites")).toBeVisible();
  await page.getByRole("button", { name: "Créer un nouveau CV" }).click();
  await expect(page.getByText("Votre CV a été généré.")).toBeVisible();
  await expect(page.getByRole("button", { name: /télécharger \(pdf\)/i })).toBeVisible();
  await expect(page.getByRole("button", { name: "DOCX" })).toBeVisible();
});

test("correcting an extracted field before generation is sent to the API", async ({ page }) => {
  await mockWorkspace(page);
  await mockResume(page);
  await page.route("**/api/v1/cv/import", (route) =>
    route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({ content, warnings: [] }),
    }),
  );

  await page.goto("/cv");
  await expect(page.getByText("CV Data", { exact: true }).first()).toBeVisible();
  await page.getByRole("button", { name: "Importer", exact: true }).click();
  await page.getByLabel("Fichier CV à importer").setInputFiles({
    name: "cv.pdf",
    mimeType: "application/pdf",
    buffer: Buffer.from("%PDF-1.4 import"),
  });
  await expect(page.getByText("Vérifiez les informations extraites")).toBeVisible();

  await page.getByLabel("Prénom").first().fill("Zoé");
  // L'aperçu décoratif de la revue suit la correction en direct (l'aperçu
  // éditeur, lui, garde encore l'ancien nom tant que rien n'est généré).
  await expect(page.locator("h1", { hasText: "Zoé Benali" })).toBeVisible();
  const createRequest = page.waitForRequest(
    (request) =>
      request.method() === "POST" &&
      request.url().endsWith("/api/v1/cv/resumes"),
  );
  await page.getByRole("button", { name: "Créer un nouveau CV" }).click();
  const request = await createRequest;
  const payload = request.postDataJSON() as {
    content: { basics: { first_name: string } };
  };
  expect(payload.content.basics.first_name).toBe("Zoé");
  await expect(page.getByText("Votre CV a été généré.")).toBeVisible();
});

test("drag and drop starts the import review", async ({ page }) => {
  await mockWorkspace(page);
  await mockResume(page);
  await page.route("**/api/v1/cv/import", (route) =>
    route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({ content, warnings: [] }),
    }),
  );

  await page.goto("/cv");
  await expect(page.getByText("CV Data", { exact: true }).first()).toBeVisible();
  await page.getByRole("button", { name: "Importer", exact: true }).click();

  await page.evaluate(() => {
    const zone = document.querySelector<HTMLElement>("[data-testid='import-dropzone']");
    if (!zone) throw new Error("dropzone introuvable");
    const transfer = new DataTransfer();
    transfer.items.add(new File(["%PDF-1.4 drop"], "cv.pdf", { type: "application/pdf" }));
    zone.dispatchEvent(
      new DragEvent("drop", { bubbles: true, cancelable: true, dataTransfer: transfer }),
    );
  });

  await expect(page.getByText("Vérifiez les informations extraites")).toBeVisible();
});

test("final import panel downloads the generated CV as PDF", async ({ page }) => {
  await mockWorkspace(page);
  await mockResume(page);
  await page.route("**/api/v1/cv/import", (route) =>
    route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({ content, warnings: [] }),
    }),
  );
  await page.route("**/api/v1/cv/resumes/r1/export*", (route) =>
    route.fulfill({
      status: 200,
      contentType: "application/pdf",
      body: Buffer.from("%PDF-1.4 test"),
    }),
  );

  await page.goto("/cv");
  await expect(page.getByText("CV Data", { exact: true }).first()).toBeVisible();
  await page.getByRole("button", { name: "Importer", exact: true }).click();
  await page.getByLabel("Fichier CV à importer").setInputFiles({
    name: "cv.pdf",
    mimeType: "application/pdf",
    buffer: Buffer.from("%PDF-1.4 import"),
  });
  await page.getByRole("button", { name: "Remplacer le CV courant" }).click();
  await expect(page.getByText("Votre CV a été généré.")).toBeVisible();

  const downloadPromise = page.waitForEvent("download");
  await page.getByRole("button", { name: /télécharger \(pdf\)/i }).click();
  const download = await downloadPromise;
  expect(download.suggestedFilename()).toBe("cv-data_cv.pdf");
});

test("guided flow: model → informations → experiences → design → download", async ({ page }) => {
  await mockWorkspace(page);
  await mockResume(page);
  await page.route("**/api/v1/cv/resumes/r1/export*", (route) =>
    route.fulfill({
      status: 200,
      contentType: "application/pdf",
      body: Buffer.from("%PDF-1.4 test"),
    }),
  );

  await page.goto("/cv");
  await expect(page.getByText("CV Data", { exact: true }).first()).toBeVisible();

  // Étape 1 : modèle
  await page.getByRole("button", { name: /^1\. Modèle$/ }).click();
  await page.getByRole("button", { name: "Modèle Chrono" }).click();
  await page.getByRole("button", { name: "Suivant", exact: true }).click();

  // Étape 2 : informations
  await expect(page.getByLabel("Prénom")).toBeVisible();
  await page.getByLabel("Prénom").fill("Léa");
  await page.getByRole("button", { name: "Suivant", exact: true }).click();

  // Étape 3 : expériences
  await page.getByRole("button", { name: /ajouter une expérience/i }).click();
  await page.getByRole("button", { name: "Suivant", exact: true }).click();

  // Étape 4 : design
  await page.getByRole("button", { name: /couleur #/i }).first().click();
  await page.getByRole("button", { name: "Suivant", exact: true }).click();

  // Étape 5 : téléchargement
  const downloadPromise = page.waitForEvent("download");
  await page.getByRole("button", { name: /télécharger \(pdf\)/i }).click();
  const download = await downloadPromise;
  expect(download.suggestedFilename()).toBe("cv-data_cv.pdf");
});

test("guided flow remembers the current step per resume", async ({ page }) => {
  await mockWorkspace(page);
  await mockResume(page);

  await page.goto("/cv");
  await expect(page.getByText("CV Data", { exact: true }).first()).toBeVisible();
  await page.getByRole("button", { name: /^4\. Design$/ }).click();
  await expect(page.getByLabel("Taille du texte", { exact: true })).toBeVisible();

  await page.reload();
  await expect(page.getByText("CV Data", { exact: true }).first()).toBeVisible();
  await expect(page.getByLabel("Taille du texte", { exact: true })).toBeVisible();
  await expect(page.getByRole("button", { name: /^4\. Design$/ })).toHaveAttribute(
    "aria-current",
    "step",
  );
});

test("detected photo is shown at review and uploaded automatically after generation", async ({ page }) => {
  await mockWorkspace(page);
  await mockResume(page);
  await page.route("**/api/v1/cv/import", (route) =>
    route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        content,
        warnings: [],
        photo_base64: tinyPngBase64,
        photo_extension: "png",
      }),
    }),
  );
  const photoUploads: string[] = [];
  await page.route("**/api/v1/cv/resumes/r1/photo", (route) => {
    if (route.request().method() === "POST") {
      photoUploads.push(`${route.request().method()} ${route.request().url()}`);
    }
    return route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({ ...resume, has_photo: true }),
    });
  });

  await page.goto("/cv");
  await expect(page.getByText("CV Data", { exact: true }).first()).toBeVisible();
  await page.getByRole("button", { name: "Importer", exact: true }).click();
  await page.getByLabel("Fichier CV à importer").setInputFiles({
    name: "cv.pdf",
    mimeType: "application/pdf",
    buffer: Buffer.from("%PDF-1.4 import"),
  });

  await expect(page.getByText("Vérifiez les informations extraites")).toBeVisible();
  await expect(page.getByAltText("Photo détectée")).toBeVisible();
  await expect(photoUploads).toHaveLength(0);

  await page.getByRole("button", { name: "Remplacer le CV courant" }).click();
  await expect(page.getByText("Votre CV a été généré.")).toBeVisible();
  expect(photoUploads).toHaveLength(1);
  expect(photoUploads[0]).toContain("/api/v1/cv/resumes/r1/photo");
});

test("import without detected photo makes no photo upload call", async ({ page }) => {
  await mockWorkspace(page);
  await mockResume(page);
  await page.route("**/api/v1/cv/import", (route) =>
    route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({ content, warnings: [], photo_base64: null, photo_extension: null }),
    }),
  );
  const photoUploads: string[] = [];
  await page.route("**/api/v1/cv/resumes/r1/photo", (route) => {
    photoUploads.push(`${route.request().method()} ${route.request().url()}`);
    return route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({ ...resume, has_photo: true }),
    });
  });

  await page.goto("/cv");
  await expect(page.getByText("CV Data", { exact: true }).first()).toBeVisible();
  await page.getByRole("button", { name: "Importer", exact: true }).click();
  await page.getByLabel("Fichier CV à importer").setInputFiles({
    name: "cv.pdf",
    mimeType: "application/pdf",
    buffer: Buffer.from("%PDF-1.4 import"),
  });

  await expect(page.getByText("Vérifiez les informations extraites")).toBeVisible();
  await page.getByRole("button", { name: "Remplacer le CV courant" }).click();
  await expect(page.getByText("Votre CV a été généré.")).toBeVisible();
  expect(photoUploads).toHaveLength(0);
});

test("AI suggestion can be applied to the summary", async ({ page }) => {
  await mockWorkspace(page);
  await mockResume(page);
  await page.route("**/api/v1/cv/ai/suggest", (route) => {
    const payload = route.request().postDataJSON() as {
      kind: string;
      language: string;
      current_text: string;
      context: Record<string, unknown>;
      resume_id?: string;
    };
    expect(payload.kind).toBe("summary");
    expect(payload.language).toBe("fr");
    expect(payload.current_text).toBe("Analyste data orientée produit.");
    expect(payload.resume_id).toBe("r1");
    expect(payload.context).toMatchObject({
      basics: { name: "Amina Benali", headline: "Data Analyst" },
      skills: ["SQL"],
    });
    return route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        text: "Nouveau résumé suggéré.",
        provider: "fake",
        model: "fake-1",
      }),
    });
  });

  await page.goto("/cv");
  await expect(page.getByText("CV Data", { exact: true }).first()).toBeVisible();
  await page.getByRole("button", { name: /^2\. Informations$/ }).click();
  await page.getByRole("button", { name: /suggestion ia/i }).first().click();

  const dialog = page.getByRole("dialog", { name: /suggestion ia/i });
  await expect(dialog.getByText("Nouveau résumé suggéré.")).toBeVisible();
  // Jamais d'auto-application : le champ est inchangé tant que « Utiliser »
  // n'a pas été cliqué.
  await expect(page.getByRole("textbox", { name: "Accroche", exact: true })).toHaveText("Analyste data orientée produit.");

  await dialog.getByRole("button", { name: "Utiliser", exact: true }).click();
  await expect(page.getByRole("textbox", { name: "Accroche", exact: true })).toHaveText("Nouveau résumé suggéré.");
  await expect(dialog).toBeHidden();
});

test("AI suggestion can be ignored without changing the summary", async ({ page }) => {
  await mockWorkspace(page);
  await mockResume(page);
  await page.route("**/api/v1/cv/ai/suggest", (route) =>
    route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        text: "Texte à ignorer.",
        provider: "fake",
        model: "fake-1",
      }),
    }),
  );

  await page.goto("/cv");
  await expect(page.getByText("CV Data", { exact: true }).first()).toBeVisible();
  await page.getByRole("button", { name: /^2\. Informations$/ }).click();
  await page.getByRole("button", { name: /suggestion ia/i }).first().click();

  const dialog = page.getByRole("dialog", { name: /suggestion ia/i });
  await expect(dialog.getByText("Texte à ignorer.")).toBeVisible();
  await dialog.getByRole("button", { name: "Ignorer", exact: true }).click();

  await expect(dialog).toBeHidden();
  await expect(page.getByRole("textbox", { name: "Accroche", exact: true })).toHaveText("Analyste data orientée produit.");
});

test("AI suggestion failure shows an error and keeps the text", async ({ page }) => {
  await mockWorkspace(page);
  await mockResume(page);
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

  await page.goto("/cv");
  await expect(page.getByText("CV Data", { exact: true }).first()).toBeVisible();
  await page.getByRole("button", { name: /^2\. Informations$/ }).click();
  await page.getByRole("button", { name: /suggestion ia/i }).first().click();

  await expect(
    page.getByText("Le service d'IA est momentanément indisponible."),
  ).toBeVisible();
  await expect(page.getByRole("dialog")).toHaveCount(0);
  await expect(page.getByRole("textbox", { name: "Accroche", exact: true })).toHaveText("Analyste data orientée produit.");
});

test("AI suggestion applies to experience achievements line by line", async ({ page }) => {
  await mockWorkspace(page);
  await mockResume(page);
  await page.route("**/api/v1/cv/ai/suggest", (route) => {
    const payload = route.request().postDataJSON() as {
      kind: string;
      context: Record<string, unknown>;
    };
    expect(payload.kind).toBe("achievements");
    expect(payload.context).toMatchObject({
      title: "Data Analyst",
      company: "Acme",
      basics: { name: "Amina Benali", headline: "Data Analyst" },
    });
    return route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        text: "- Dashboards refondus\n- Pipeline data automatisé",
        provider: "fake",
        model: "fake-1",
      }),
    });
  });

  await page.goto("/cv");
  await expect(page.getByText("CV Data", { exact: true }).first()).toBeVisible();
  await page.getByRole("button", { name: /^3\. Expériences$/ }).click();
  await page
    .getByRole("button", { name: /suggestion ia.*réalisations/i })
    .first()
    .click();

  const dialog = page.getByRole("dialog", { name: /suggestion ia/i });
  await expect(dialog.getByText(/Dashboards refondus/)).toBeVisible();
  await dialog.getByRole("button", { name: "Utiliser", exact: true }).click();

  await expect(
    page.getByLabel("Réalisations de l'expérience", { exact: true }).first(),
  ).toHaveValue("Dashboards refondus\nPipeline data automatisé");
});

test("reordering entries and sections, hiding a section", async ({ page }) => {
  await mockWorkspace(page);
  await mockResume(page);
  await page.goto("/cv");
  await expect(page.getByText("CV Data", { exact: true }).first()).toBeVisible();
  await page.getByRole("button", { name: /^3\. Expériences$/ }).click();
  await page.getByRole("button", { name: /ajouter une expérience/i }).click();
  // Renseigner la 2e expérience pour qu'elle soit rendue dans l'aperçu.
  // (les <Field> n'associent pas leur label à l'input : ciblage structurel)
  await page.locator('div:has(> label:text-is("Poste")) > input').last().fill("Product Manager");
  await page.locator('div:has(> label:text-is("Entreprise")) > input').last().fill("Betacorp");
  const preview = page.getByRole("article", { name: /aperçu du cv/i });
  await expect(preview.getByText("Product Manager")).toBeVisible();

  const patchRequest = page.waitForRequest(
    (request) => request.method() === "PATCH" && request.url().includes("/api/v1/cv/resumes/r1"),
  );
  await page.getByRole("button", { name: /descendre l'expérience/i }).first().click();
  const payload = (await patchRequest).postDataJSON() as {
    content: { experiences: { title: string }[] };
  };
  // Un déplacement effectif inverse l'ordre envoyé au PATCH…
  expect(payload.content.experiences.map((item) => item.title)).toEqual([
    "Product Manager",
    "Data Analyst",
  ]);
  // …et l'ordre rendu dans l'aperçu suit (entreprise de la 2e avant celle de la 1re).
  await expect
    .poll(() =>
      preview.evaluate((element) => {
        const text = element.textContent ?? "";
        return text.indexOf("Betacorp") >= 0 && text.indexOf("Betacorp") < text.indexOf("Acme");
      }),
    )
    .toBe(true);

  await page.getByRole("button", { name: /masquer langues/i }).click();
  await expect(preview.getByText("Français", { exact: true })).toBeHidden();
});

test("translating a CV creates a translated copy without touching the original", async ({ page }) => {
  await mockWorkspace(page);
  await mockResume(page);
  await page.addInitScript(() => {
    window.localStorage.setItem("cv-step:r1", "5");
  });
  await page.route("**/api/v1/cv/resumes/r1/translate", (route) =>
    route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        content: { ...content, summary: "Product-oriented data analyst." },
        provider: "fake",
        model: "fake-1",
      }),
    }),
  );
  const captured: { payload: Record<string, unknown> | null } = { payload: null };
  await page.route("**/api/v1/cv/resumes", (route) => {
    if (route.request().method() === "POST") {
      const payload = route.request().postDataJSON() as Record<string, unknown>;
      captured.payload = payload;
      return route.fulfill({
        status: 201,
        contentType: "application/json",
        body: JSON.stringify({
          ...resume,
          id: "r3",
          title: "CV Data (EN)",
          language: "en",
          content: payload.content,
        }),
      });
    }
    return route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify([summary]),
    });
  });

  await page.goto("/cv");
  await expect(page.getByText("CV Data", { exact: true }).first()).toBeVisible();
  await page.getByRole("button", { name: /^traduire$/i }).click();
  const configDialog = page.getByRole("dialog", { name: /traduire le cv/i });
  await expect(configDialog).toBeVisible();
  await configDialog.getByRole("button", { name: /^traduire$/i }).click();

  const previewDialog = page.getByRole("dialog", { name: /aperçu de la traduction/i });
  await expect(previewDialog).toBeVisible();
  await previewDialog.getByRole("button", { name: /créer la version traduite/i }).click();

  await expect(page.getByText("Version EN créée.")).toBeVisible();
  expect(captured.payload?.language).toBe("en");
  expect((captured.payload?.content as { summary: string }).summary).toBe(
    "Product-oriented data analyst.",
  );
});

test("creating a cover letter from the CV opens the editor", async ({ page }) => {
  await mockWorkspace(page);
  await mockResume(page);
  await page.addInitScript(() => {
    window.localStorage.setItem("cv-step:r1", "5");
  });
  const createdLetter = {
    id: "cl-new",
    title: "Lettre de motivation – Data Analyst",
    recipient_name: "",
    recipient_company: "Acme",
    recipient_address: "",
    job_title: "Data Analyst",
    city: "Paris",
    body: "",
    resume_id: "r1",
    template_key: "classic",
    accent_color: "#2563EB",
    font_family: "helvetica",
    font_size: 10,
    line_spacing: 1.15,
    language: "fr",
    status: "draft",
    created_at: "2026-01-03T00:00:00Z",
    updated_at: "2026-01-03T00:00:00Z",
  };
  await page.route("**/api/v1/cv/cover-letters", (route) => {
    if (route.request().method() === "POST") {
      return route.fulfill({
        status: 201,
        contentType: "application/json",
        body: JSON.stringify(createdLetter),
      });
    }
    return route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify([
        {
          id: createdLetter.id,
          title: createdLetter.title,
          job_title: createdLetter.job_title,
          updated_at: createdLetter.updated_at,
        },
      ]),
    });
  });
  await page.route("**/api/v1/cv/cover-letters/cl-new", (route) =>
    route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify(createdLetter),
    }),
  );

  await page.goto("/cv");
  await expect(page.getByText("CV Data", { exact: true }).first()).toBeVisible();
  await page.getByRole("button", { name: /lettre de motivation/i }).click();
  const dialog = page.getByRole("dialog", { name: /nouvelle lettre de motivation/i });
  await dialog.getByLabel("Poste visé").fill("Data Analyst");
  await dialog.getByLabel("Entreprise").fill("Acme");
  await dialog.getByRole("button", { name: /créer et ouvrir/i }).click();

  await expect(page).toHaveURL(/\/cover-letters\?letter=cl-new/);
});

test("rich text toolbar formats the summary and autosaves canonical HTML", async ({ page }) => {
  await mockWorkspace(page);
  await mockResume(page);

  await page.goto("/cv");
  await expect(page.getByText("CV Data", { exact: true }).first()).toBeVisible();
  await page.getByRole("button", { name: /^2\. Informations$/ }).click();

  const editor = page.getByRole("textbox", { name: "Accroche", exact: true });
  await expect(editor).toHaveText("Analyste data orientée produit.");
  await editor.click();
  await editor.press("Control+A");

  const patchRequest = page.waitForRequest(
    (request) => request.method() === "PATCH" && request.url().includes("/api/v1/cv/resumes/r1"),
  );
  await page.getByRole("button", { name: "Gras", exact: true }).click();
  const payload = (await patchRequest).postDataJSON() as {
    content: { summary: string };
  };
  expect(payload.content.summary).toContain("<b>Analyste data orientée produit.</b>");

  const preview = page.getByRole("article", { name: /aperçu du cv/i });
  await expect(preview.locator("b")).toContainText("Analyste data orientée produit.");
});
