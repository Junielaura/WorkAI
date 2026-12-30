export type PaymentReturnFeedback = {
  variant: "info" | "success" | "warning" | "danger";
  message: string;
};

export type PaymentReturnDetails = {
  status?: string;
  amount_cents?: number;
  currency?: string;
  kind?: string | null;
};

const ADMIN_ROLES = new Set(["owner", "admin"]);

export function adminRoleCanAccess(role: string | null | undefined): boolean {
  return typeof role === "string" && ADMIN_ROLES.has(role);
}

export function formatAmountCents(cents: number, currency: string): string {
  const amount = (cents / 100).toFixed(2).replace(".", ",");
  return `${amount} ${currency.toUpperCase()}`;
}

export function planLimitLabel(limit: number | null | undefined, unit: string): string {
  if (limit === null || limit === undefined) return "Illimité";
  return `${limit} ${unit}`;
}

type QueryValue = string | number | boolean | null | undefined;

export function buildAdminQuery(params: Record<string, QueryValue>): string {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value === null || value === undefined || value === "") continue;
    search.set(key, String(value));
  }
  const query = search.toString();
  return query ? `?${query}` : "";
}

export function paymentReturnFeedback(
  search: string,
  payment?: PaymentReturnDetails | null,
): PaymentReturnFeedback | null {
  const params = new URLSearchParams(search);
  const purchase = params.get("purchase");
  if (!purchase) return null;

  if (purchase === "cancelled" || purchase === "canceled") {
    return {
      variant: "warning",
      message: "Paiement annulé. Aucun montant n'a été débité.",
    };
  }

  if (purchase === "failed" || purchase === "error") {
    return {
      variant: "danger",
      message: "Le paiement a échoué. Vous pouvez réessayer depuis cette page.",
    };
  }

  if (purchase !== "success") return null;

  if (!payment) {
    return {
      variant: "info",
      message: "Paiement reçu. La confirmation de votre prestataire est en cours de traitement.",
    };
  }

  if (payment.status === "paid") {
    const amount =
      payment.amount_cents !== undefined && payment.currency
        ? formatAmountCents(payment.amount_cents, payment.currency)
        : null;
    return {
      variant: "success",
      message: amount
        ? `Paiement confirmé : ${amount}.`
        : "Paiement confirmé. Merci de votre achat.",
    };
  }

  if (payment.status === "pending") {
    return {
      variant: "info",
      message: "Paiement en cours de traitement. Cette page sera mise à jour dès confirmation.",
    };
  }

  if (payment.status === "failed" || payment.status === "canceled") {
    return {
      variant: "danger",
      message: "Le paiement a échoué. Vous pouvez réessayer depuis cette page.",
    };
  }

  return {
    variant: "info",
    message: "Paiement reçu. La confirmation de votre prestataire est en cours de traitement.",
  };
}

export function saveBlob(blob: Blob, filename: string): void {
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  URL.revokeObjectURL(url);
}
