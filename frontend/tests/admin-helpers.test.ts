import { describe, expect, it } from "vitest";
import {
  adminRoleCanAccess,
  buildAdminQuery,
  formatAmountCents,
  paymentReturnFeedback,
  planLimitLabel,
} from "../lib/admin-helpers";

describe("admin helpers", () => {
  it("autorise seulement owner et admin", () => {
    expect(adminRoleCanAccess("owner")).toBe(true);
    expect(adminRoleCanAccess("admin")).toBe(true);
    expect(adminRoleCanAccess("collaborator")).toBe(false);
    expect(adminRoleCanAccess("reader")).toBe(false);
    expect(adminRoleCanAccess(null)).toBe(false);
  });

  it("formate les montants en centimes", () => {
    expect(formatAmountCents(4900, "EUR")).toBe("49,00 EUR");
    expect(formatAmountCents(5, "eur")).toBe("0,05 EUR");
  });

  it("formate les limites de plan", () => {
    expect(planLimitLabel(null, "documents")).toBe("Illimité");
    expect(planLimitLabel(50, "documents")).toBe("50 documents");
    expect(planLimitLabel(1, "documents")).toBe("1 documents");
  });

  it("construit une query string sans valeurs vides", () => {
    expect(
      buildAdminQuery({ limit: 25, offset: 0, action: "admin.plan.update", q: "" }),
    ).toBe("?limit=25&offset=0&action=admin.plan.update");
    expect(buildAdminQuery({})).toBe("");
  });

  it("produit un retour de paiement pour annulation, succès et absence de paramètre", () => {
    expect(paymentReturnFeedback("")).toBeNull();
    const cancelled = paymentReturnFeedback("?purchase=cancelled");
    expect(cancelled?.variant).toBe("warning");
    expect(cancelled?.message).toContain("annulé");

    const pending = paymentReturnFeedback("?purchase=success&reference=pay_1", {
      status: "pending",
      amount_cents: 4900,
      currency: "EUR",
      kind: "plan_change",
    });
    expect(pending?.variant).toBe("info");
    expect(pending?.message).toContain("en cours");

    const paid = paymentReturnFeedback("?purchase=success&reference=pay_1", {
      status: "paid",
      amount_cents: 4900,
      currency: "EUR",
      kind: "plan_change",
    });
    expect(paid?.variant).toBe("success");
    expect(paid?.message).toContain("49,00 EUR");

    const unknown = paymentReturnFeedback("?purchase=success&reference=pay_1");
    expect(unknown?.variant).toBe("info");
  });
});
