import { expect, test, type Page } from "@playwright/test";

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

function contentFor(firstName: string, lastName: string, summaryText: string) {
  return {
    basics: { ...basics, first_name: firstName, last_name: lastName },
    summary: summaryText,
    experiences: [],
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
}

function resumeFor(id: string, title: string, firstName: string, lastName: string, summaryText: string) {
  return {
    id,
    title,
    template_key: "classic",
    accent_color: "#2563EB",
    font_family: "helvetica",
    font_size: 10,
    line_spacing: 1.15,
    language: "fr",
    job_description: "",
    status: "complete",
    has_photo: false,
    content: contentFor(firstName, lastName, summaryText),
    created_at: "2026-01-01T00:00:00Z",
    updated_at: "2026-01-02T00:00:00Z",
  };
}

function summaryOf(resume: ReturnType<typeof resumeFor>) {
  return {
    id: resume.id,
    title: resume.title,
    template_key: resume.template_key,
    accent_color: resume.accent_color,
    status: resume.status,
    has_photo: resume.has_photo,
    updated_at: resume.updated_at,
  };
}

const analysisResult = {
  ats_score: 78,
  job_match_score: 64,
  checks: [
    {
      id: "contact",
      label: "Coordonnées",
      status: "pass",
      weight: 1,
      detail: "Email et téléphone présents.",
      suggestion: "",
    },
  ],
  keywords: {
    matched: ["SQL"],
    missing: ["Power BI", "Python"],
    coverage: 50,
  },
  action_verbs: ["analysé"],
  weak_verbs: [],
  quantified_count: 0,
  quantified_ratio: 0,
  date_issues: [],
  missing_fields: [],
  word_count: 120,
  page_estimate: 1,
  spelling_issues: [],
  top_fixes: ["Ajoutez des résultats chiffrés."],
};

async function mockTools(
  page: Page,
  options: { withSecond?: boolean; initialShare?: boolean } = {},
) {
  const r1 = resumeFor("r1", "CV Data", "Amina", "Benali", "Analyste data orientée produit.");
  const r2 = resumeFor("r2", "CV Design", "Sofia", "Martin", "Designer produit.");
  const resumes = new Map<string, any>([
    ["r1", r1],
    ["r2", r2],
  ]);
  const allIds = options.withSecond ? ["r1", "r2"] : ["r1"];
  let share = { enabled: options.initialShare ?? false, token: options.initialShare ? "tok123" : null as string | null };
  let versions = [
    { id: "v1", label: "Version initiale", source: "manual", created_at: "2026-01-01T10:00:00Z" },
  ];
  let comments = [
    {
      id: "c1",
      resume_id: "r1",
      author_id: "u2",
      author_name: "Camille",
      section_key: "summary",
      body: "Précisez vos années d'expérience.",
      resolved: false,
      created_at: "2026-01-02T10:00:00Z",
      updated_at: "2026-01-02T10:00:00Z",
    },
  ];
  let collaborators = [
    {
      id: "col1",
      user_id: "u3",
      email: "lea@example.com",
      full_name: "Léa Martin",
      role: "viewer",
      created_at: "2026-01-03T10:00:00Z",
    },
  ];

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

  await page.route("**/api/v1/cv/resumes", (route) => {
    if (route.request().method() === "POST") {
      const payload = route.request().postDataJSON() as Record<string, any>;
      const created = {
        ...resumeFor("r-new", payload.title ?? "Mon CV", "Nadia", "Importée", payload.content?.summary ?? ""),
        ...payload,
        id: "r-new",
        status: "complete",
      };
      resumes.set("r-new", created);
      return route.fulfill({ status: 201, contentType: "application/json", body: JSON.stringify(created) });
    }
    return route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify(allIds.map((id) => summaryOf(resumes.get(id)))),
    });
  });

  await page.route("**/api/v1/cv/resumes/r1", (route) => {
    const method = route.request().method();
    if (method === "PATCH") {
      const patch = route.request().postDataJSON() as Record<string, any>;
      const next = { ...resumes.get("r1"), ...patch, updated_at: "2026-01-04T00:00:00Z" };
      resumes.set("r1", next);
      return route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(next) });
    }
    if (method === "DELETE") return route.fulfill({ status: 204, body: "" });
    return route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(resumes.get("r1")) });
  });
  await page.route("**/api/v1/cv/resumes/r2", (route) =>
    route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(resumes.get("r2")) }),
  );
  await page.route("**/api/v1/cv/resumes/r-new", (route) =>
    route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(resumes.get("r-new")) }),
  );

  await page.route("**/api/v1/cv/analysis", (route) =>
    route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(analysisResult) }),
  );

  await page.route("**/api/v1/cv/ai/suggest", (route) =>
    route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        text: "Analyste data passionnée par les produits mesurables.",
        provider: "mock",
        model: "mock-model",
      }),
    }),
  );

  await page.route("**/api/v1/cv/resumes/r1/rewrite", (route) => {
    const current = resumes.get("r1");
    const rewrittenContent = { ...current.content, summary: "Accroche réécrite par l'IA." };
    return route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        content: rewrittenContent,
        changes: [
          {
            field: "summary",
            label: "Accroche",
            before: current.content.summary,
            after: rewrittenContent.summary,
          },
        ],
        warnings: [],
        provider: "mock",
        model: "mock-model",
      }),
    });
  });

  await page.route("**/api/v1/cv/resumes/r1/versions", (route) => {
    if (route.request().method() === "POST") {
      const payload = route.request().postDataJSON() as { label: string };
      const version = {
        id: `v${versions.length + 1}`,
        label: payload.label,
        source: "manual",
        created_at: "2026-01-05T10:00:00Z",
      };
      versions = [...versions, version];
      return route.fulfill({ status: 201, contentType: "application/json", body: JSON.stringify({ ...version, snapshot: {} }) });
    }
    return route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(versions) });
  });
  await page.route("**/api/v1/cv/resumes/r1/versions/*/restore", (route) => {
    const restored = { ...resumes.get("r1"), title: "CV Data restauré" };
    resumes.set("r1", restored);
    return route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(restored) });
  });
  await page.route("**/api/v1/cv/resumes/r1/versions/*", (route) => {
    const id = route.request().url().split("/").pop();
    versions = versions.filter((version) => version.id !== id);
    return route.fulfill({ status: 204, body: "" });
  });

  await page.route("**/api/v1/cv/resumes/r1/share", (route) => {
    const method = route.request().method();
    if (method === "GET") {
      return route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(share) });
    }
    if (method === "POST") {
      share = { enabled: true, token: "tok123" };
      return route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(share) });
    }
    share = { enabled: false, token: null };
    return route.fulfill({ status: 204, body: "" });
  });

  await page.route("**/api/v1/cv/resumes/r1/comments", (route) => {
    if (route.request().method() === "POST") {
      const payload = route.request().postDataJSON() as { section_key: string; body: string };
      const created = {
        id: `c${comments.length + 1}`,
        resume_id: "r1",
        author_id: "u1",
        author_name: "Amina Benali",
        section_key: payload.section_key,
        body: payload.body,
        resolved: false,
        created_at: "2026-01-06T10:00:00Z",
        updated_at: "2026-01-06T10:00:00Z",
      };
      comments = [...comments, created];
      return route.fulfill({ status: 201, contentType: "application/json", body: JSON.stringify(created) });
    }
    return route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(comments) });
  });
  await page.route("**/api/v1/cv/comments/*", (route) => {
    const id = route.request().url().split("/").pop();
    if (route.request().method() === "PATCH") {
      const patch = route.request().postDataJSON() as { resolved?: boolean };
      comments = comments.map((comment) =>
        comment.id === id ? { ...comment, resolved: patch.resolved ?? comment.resolved } : comment,
      );
      return route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify(comments.find((comment) => comment.id === id)),
      });
    }
    comments = comments.filter((comment) => comment.id !== id);
    return route.fulfill({ status: 204, body: "" });
  });

  await page.route("**/api/v1/cv/resumes/r1/collaborators", (route) => {
    if (route.request().method() === "POST") {
      const payload = route.request().postDataJSON() as { email: string; role: string };
      const created = {
        id: `col${collaborators.length + 1}`,
        user_id: `u${collaborators.length + 3}`,
        email: payload.email,
        full_name: "Nouveau Collaborateur",
        role: payload.role,
        created_at: "2026-01-07T10:00:00Z",
      };
      collaborators = [...collaborators, created];
      return route.fulfill({ status: 201, contentType: "application/json", body: JSON.stringify(created) });
    }
    return route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(collaborators) });
  });
  await page.route("**/api/v1/cv/resumes/r1/collaborators/*", (route) => {
    const userId = route.request().url().split("/").pop();
    collaborators = collaborators.filter((collaborator) => collaborator.user_id !== userId);
    return route.fulfill({ status: 204, body: "" });
  });

  const importedContent = contentFor("Nadia", "Importée", "Accroche importée.");
  await page.route("**/api/v1/cv/import", (route) =>
    route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        content: importedContent,
        warnings: ["Téléphone non détecté."],
        photo_base64: null,
        photo_extension: null,
      }),
    }),
  );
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
  await page.route("**/api/v1/cv/import/linkedin/authorize", (route) =>
    route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({ configured: false, authorize_url: null }),
    }),
  );

  return { resumes };
}

test("les pages du sous-menu CV partagent le CV courant et restaurent le choix", async ({ page }) => {
  await mockTools(page, { withSecond: true });
  await page.goto("/cv/analysis");
  await expect(page.getByRole("heading", { level: 1, name: "Analyse ATS" })).toBeVisible();
  const select = page.getByLabel("CV courant");
  await expect(select).toHaveValue("r1");

  await select.selectOption("r2");
  await expect(page).toHaveURL(/\/cv\/analysis\?resume=r2/);
  await expect(select).toHaveValue("r2");

  await page.goto("/cv/history");
  await expect(page.getByLabel("CV courant")).toHaveValue("r2");

  await page.getByRole("link", { name: /ouvrir dans l'éditeur/i }).click();
  await expect(page).toHaveURL(/\/cv\?resume=r2/);
  await expect(page.getByText("CV Design", { exact: true }).first()).toBeVisible();
});

test("le menu latéral ouvre les pages du sous-menu Mon CV", async ({ page }) => {
  await mockTools(page);
  await page.goto("/dashboard");
  await page.getByRole("button", { name: "Mon CV" }).click();
  await page.getByRole("link", { name: "Analyse ATS" }).click();
  await expect(page).toHaveURL(/\/cv\/analysis/);
  await expect(page.getByRole("heading", { level: 1, name: "Analyse ATS" })).toBeVisible();
});

test("la page Analyse ATS lance l'analyse et affiche le score", async ({ page }) => {
  await mockTools(page);
  const requestPromise = page.waitForRequest(
    (request) => request.url().includes("/api/v1/cv/analysis") && request.method() === "POST",
  );
  await page.goto("/cv/analysis");
  await page.getByRole("button", { name: "Lancer l'analyse ATS" }).click();
  await requestPromise;
  await expect(page.getByText("Score ATS : 78%")).toBeVisible();
  await expect(page.getByText("Ajoutez des résultats chiffrés.")).toBeVisible();
});

test("la page Matching Offre enregistre l'offre et ajoute les compétences manquantes", async ({ page }) => {
  await mockTools(page);
  await page.goto("/cv/job-match");
  await page.getByLabel("Description de l'offre").fill("Data analyst SQL et Power BI");
  const patchPromise = page.waitForRequest(
    (request) =>
      request.method() === "PATCH" &&
      request.url().includes("/api/v1/cv/resumes/r1") &&
      Boolean((request.postDataJSON() as Record<string, any>).job_description),
  );
  await page.getByRole("button", { name: "Analyser l'offre" }).click();
  const patch = await patchPromise;
  expect((patch.postDataJSON() as Record<string, any>).job_description).toBe(
    "Data analyst SQL et Power BI",
  );
  await expect(page.getByText("Adéquation avec l'offre : 64%")).toBeVisible();

  await page.getByRole("button", { name: "Ajouter les mots-clés manquants" }).click();
  await expect(page.getByText("Mots-clés manquants ajoutés aux compétences.")).toBeVisible();
});

test("la page Suggestions IA applique une réécriture et une suggestion", async ({ page }) => {
  await mockTools(page);
  await page.goto("/cv/suggestions");

  await page.getByRole("button", { name: "Réécrire avec l'IA" }).click();
  await expect(page.getByRole("dialog", { name: "Réécriture IA" })).toBeVisible();
  await page.getByRole("button", { name: "Appliquer la sélection" }).click();
  await expect(page.getByText("Réécriture appliquée au CV.")).toBeVisible();

  await page.getByRole("button", { name: "Suggérer un profil" }).click();
  await expect(page.getByRole("dialog", { name: "Suggestion IA" })).toBeVisible();
  await page.getByRole("button", { name: "Utiliser" }).click();
  await expect(page.getByText("Suggestion appliquée au profil du CV.")).toBeVisible();
});

test("la page Historique crée, restaure et supprime des versions", async ({ page }) => {
  await mockTools(page);
  await page.goto("/cv/history");
  await expect(page.getByText("Version initiale")).toBeVisible();
  await page.getByLabel("Libellé").fill("Avant refonte");
  await page.getByRole("button", { name: "Créer une version" }).click();
  await expect(page.getByText("Version « Avant refonte » créée.")).toBeVisible();
  await expect(page.getByText("Avant refonte", { exact: true })).toBeVisible();

  await page.getByRole("button", { name: "Restaurer" }).first().click();
  await expect(page.getByText("Version restaurée.")).toBeVisible();
  await expect(page.getByText("Version actuelle : CV Data restauré")).toBeVisible();
  await page
    .getByRole("listitem")
    .filter({ hasText: "Avant refonte" })
    .getByRole("button", { name: "Supprimer" })
    .click();
  await expect(page.getByText("Avant refonte", { exact: true })).toHaveCount(0);
});

test("la page Partage public active et révoque le lien", async ({ page }) => {
  await mockTools(page);
  await page.goto("/cv/share");
  await page.getByRole("button", { name: "Activer le partage" }).click();
  const link = page.getByLabel("Lien de partage");
  await expect(link).toBeVisible();
  await expect(link).toHaveValue(/\/cv\/public\/tok123$/);
  await page.getByRole("button", { name: "Révoquer le partage" }).click();
  await expect(page.getByRole("button", { name: "Activer le partage" })).toBeVisible();
});

test("la page Commentaires ajoute et résout un commentaire", async ({ page }) => {
  await mockTools(page);
  await page.goto("/cv/comments");
  await expect(page.getByText("Précisez vos années d'expérience.")).toBeVisible();
  await page.getByLabel("Commentaire").fill("Ajoutez vos certifications.");
  await page.getByRole("button", { name: "Ajouter" }).click();
  await expect(page.getByText("Ajoutez vos certifications.")).toBeVisible();
  await page.getByRole("button", { name: "Résoudre" }).first().click();
  await expect(page.getByRole("button", { name: "Réouvrir" }).first()).toBeVisible();
});

test("la page Collaborateurs ajoute et retire un collaborateur", async ({ page }) => {
  await mockTools(page);
  await page.goto("/cv/collaborators");
  await expect(page.getByText("Léa Martin")).toBeVisible();
  await page.getByLabel("Email").fill("nouveau@example.com");
  await page.getByRole("button", { name: "Ajouter" }).click();
  await expect(page.getByText("Nouveau Collaborateur")).toBeVisible();
  await page.getByRole("button", { name: "Retirer" }).last().click();
  await expect(page.getByText("Nouveau Collaborateur")).toHaveCount(0);
});

test("la page Import OCR extrait un CV et remplace le CV courant", async ({ page }) => {
  await mockTools(page);
  await page.goto("/cv/import");
  await page.getByLabel("Fichier CV à importer").setInputFiles({
    name: "cv.pdf",
    mimeType: "application/pdf",
    buffer: Buffer.from("%PDF-1.4 cv"),
  });
  await expect(page.getByText("Vérifiez les informations extraites")).toBeVisible();
  await expect(page.getByLabel("Prénom")).toHaveValue("Nadia");
  await expect(page.getByText(/Téléphone non détecté/)).toBeVisible();
  await page.getByRole("button", { name: "Remplacer le CV courant" }).click();
  await expect(page).toHaveURL(/\/cv\?resume=r1/);
});

test("la page LinkedIn explique le parcours PDF et l'OAuth non configuré", async ({ page }) => {
  await mockTools(page);
  await page.goto("/cv/linkedin");
  await page.getByLabel("URL du profil LinkedIn").fill("https://www.linkedin.com/in/amina");
  await page.getByRole("button", { name: "Continuer" }).click();
  await expect(page.getByText(/enregistrer au format pdf/i)).toBeVisible();
  await page.getByRole("button", { name: "Importer via OAuth LinkedIn" }).click();
  await expect(page.getByText(/connexion OAuth LinkedIn n'est pas configurée/i)).toBeVisible();
});
