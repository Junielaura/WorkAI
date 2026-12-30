"use client";

import { Plus, Trash2 } from "lucide-react";
import { useState } from "react";

import { Alert, Button, Input, Label } from "@/components/ui";
import type { AdminPlan, AdminPlanPayload } from "@/lib/api";

type FeatureRow = {
  key: string;
  label: string;
  limit: string;
  unit: string;
  sort_order: string;
};

type PlanFormProps = {
  initial?: AdminPlan;
  mode: "create" | "edit";
  submitLabel?: string;
  onSubmit: (payload: AdminPlanPayload) => Promise<void>;
  onCancel?: () => void;
};

const textareaClass =
  "w-full min-h-20 rounded-lg border border-border bg-surface px-3 py-2 text-sm text-foreground placeholder:text-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue";

function initialFeatures(plan?: AdminPlan): FeatureRow[] {
  if (!plan || plan.features.length === 0) return [];
  return [...plan.features]
    .sort((a, b) => a.sort_order - b.sort_order)
    .map((feature) => ({
      key: feature.key,
      label: feature.label,
      limit: feature.limit_value === null ? "" : String(feature.limit_value),
      unit: feature.unit ?? "",
      sort_order: String(feature.sort_order),
    }));
}

export function PlanForm({
  initial,
  mode,
  submitLabel,
  onSubmit,
  onCancel,
}: PlanFormProps) {
  const prefix = mode === "edit" && initial ? `plan-${initial.id}` : "plan-new";
  const [code, setCode] = useState(initial?.code ?? "");
  const [name, setName] = useState(initial?.name ?? "");
  const [description, setDescription] = useState(initial?.description ?? "");
  const [price, setPrice] = useState(
    initial ? String(initial.price_monthly) : "0",
  );
  const [currency, setCurrency] = useState(initial?.currency ?? "EUR");
  const [isPublic, setIsPublic] = useState(initial?.is_public ?? true);
  const [isActive, setIsActive] = useState(initial?.is_active ?? true);
  const [sortOrder, setSortOrder] = useState(
    initial ? String(initial.sort_order) : "0",
  );
  const [features, setFeatures] = useState<FeatureRow[]>(() =>
    initialFeatures(initial),
  );
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  function updateFeature(index: number, patch: Partial<FeatureRow>) {
    setFeatures((prev) =>
      prev.map((feature, current) =>
        current === index ? { ...feature, ...patch } : feature,
      ),
    );
  }

  function addFeature() {
    setFeatures((prev) => [
      ...prev,
      {
        key: "",
        label: "",
        limit: "",
        unit: "",
        sort_order: String(prev.length),
      },
    ]);
  }

  function removeFeature(index: number) {
    setFeatures((prev) => prev.filter((_, current) => current !== index));
  }

  function buildPayload(): AdminPlanPayload | null {
    const cleanCode = code.trim();
    const cleanName = name.trim();
    const numericPrice = Number(price);
    const numericSort = Number(sortOrder);

    if (!/^[a-z0-9][a-z0-9_-]*$/.test(cleanCode) || cleanCode.length < 2) {
      setError("Le code doit contenir au moins 2 caractères en minuscules, chiffres, - ou _.");
      return null;
    }
    if (!cleanName) {
      setError("Le nom de l'offre est obligatoire.");
      return null;
    }
    if (!Number.isFinite(numericPrice) || numericPrice < 0) {
      setError("Le prix mensuel doit être un nombre positif ou nul.");
      return null;
    }
    if (!Number.isInteger(numericSort) || numericSort < 0) {
      setError("L'ordre de tri doit être un entier positif ou nul.");
      return null;
    }
    const cleanCurrency = currency.trim().toUpperCase();
    if (!/^[A-Z]{3}$/.test(cleanCurrency)) {
      setError("La devise doit être un code de 3 lettres (ex. EUR).");
      return null;
    }

    const payloadFeatures: AdminPlanPayload["features"] = [];
    const seenKeys = new Set<string>();
    for (const feature of features) {
      const featureKey = feature.key.trim();
      const featureLabel = feature.label.trim();
      if (!/^[a-z0-9_]+$/.test(featureKey)) {
        setError(
          "Chaque clé de fonctionnalité doit être en minuscules, chiffres ou _ (sans espace).",
        );
        return null;
      }
      if (seenKeys.has(featureKey)) {
        setError(`La clé de fonctionnalité « ${featureKey} » est en double.`);
        return null;
      }
      if (!featureLabel) {
        setError("Chaque fonctionnalité doit avoir un libellé.");
        return null;
      }
      let limitValue: number | null = null;
      if (feature.limit.trim() !== "") {
        limitValue = Number(feature.limit);
        if (!Number.isInteger(limitValue) || limitValue < 0) {
          setError(
            `La limite de « ${featureLabel} » doit être un entier positif ou vide (illimité).`,
          );
          return null;
        }
      }
      const featureSort = Number(feature.sort_order || "0");
      if (!Number.isInteger(featureSort) || featureSort < 0) {
        setError(`L'ordre de « ${featureLabel} » doit être un entier positif.`);
        return null;
      }
      seenKeys.add(featureKey);
      payloadFeatures.push({
        key: featureKey,
        label: featureLabel,
        limit_value: limitValue,
        unit: feature.unit.trim() || null,
        sort_order: featureSort,
      });
    }

    return {
      code: cleanCode,
      name: cleanName,
      description: description.trim() || null,
      price_monthly: numericPrice,
      currency: cleanCurrency,
      is_public: isPublic,
      is_active: isActive,
      sort_order: numericSort,
      features: payloadFeatures,
    };
  }

  async function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    const payload = buildPayload();
    if (!payload) return;
    setSaving(true);
    try {
      await onSubmit(payload);
    } catch (err) {
      setError(
        err instanceof Error && err.message
          ? err.message
          : "Enregistrement de l'offre impossible.",
      );
    } finally {
      setSaving(false);
    }
  }

  return (
    <form className="space-y-4" onSubmit={handleSubmit}>
      {error ? <Alert variant="danger">{error}</Alert> : null}

      <div className="grid gap-3 sm:grid-cols-2">
        <div className="space-y-1.5">
          <Label htmlFor={`${prefix}-code`}>Code</Label>
          <Input
            id={`${prefix}-code`}
            value={code}
            onChange={(event) => setCode(event.target.value)}
            placeholder="enterprise"
            required
          />
        </div>
        <div className="space-y-1.5">
          <Label htmlFor={`${prefix}-name`}>Nom</Label>
          <Input
            id={`${prefix}-name`}
            value={name}
            onChange={(event) => setName(event.target.value)}
            placeholder="Enterprise"
            required
          />
        </div>
      </div>

      <div className="space-y-1.5">
        <Label htmlFor={`${prefix}-description`}>Description</Label>
        <textarea
          id={`${prefix}-description`}
          className={textareaClass}
          value={description}
          onChange={(event) => setDescription(event.target.value)}
          placeholder="Offre sur mesure pour les organisations."
        />
      </div>

      <div className="grid gap-3 sm:grid-cols-3">
        <div className="space-y-1.5">
          <Label htmlFor={`${prefix}-price`}>Prix mensuel</Label>
          <Input
            id={`${prefix}-price`}
            type="number"
            min="0"
            step="0.01"
            value={price}
            onChange={(event) => setPrice(event.target.value)}
          />
        </div>
        <div className="space-y-1.5">
          <Label htmlFor={`${prefix}-currency`}>Devise</Label>
          <Input
            id={`${prefix}-currency`}
            value={currency}
            maxLength={3}
            onChange={(event) => setCurrency(event.target.value.toUpperCase())}
          />
        </div>
        <div className="space-y-1.5">
          <Label htmlFor={`${prefix}-sort`}>Ordre de tri</Label>
          <Input
            id={`${prefix}-sort`}
            type="number"
            min="0"
            step="1"
            value={sortOrder}
            onChange={(event) => setSortOrder(event.target.value)}
          />
        </div>
      </div>

      <div className="flex flex-wrap gap-5 text-sm">
        <label className="inline-flex items-center gap-2">
          <input
            type="checkbox"
            checked={isPublic}
            onChange={(event) => setIsPublic(event.target.checked)}
          />
          Offre publique
        </label>
        <label className="inline-flex items-center gap-2">
          <input
            type="checkbox"
            checked={isActive}
            onChange={(event) => setIsActive(event.target.checked)}
          />
          Offre active
        </label>
      </div>

      <div className="space-y-2">
        <div className="flex items-center justify-between gap-2">
          <p className="text-sm font-medium">Fonctionnalités et quotas</p>
          <Button type="button" variant="secondary" size="sm" onClick={addFeature}>
            <Plus className="h-3.5 w-3.5" /> Ajouter
          </Button>
        </div>
        {features.length === 0 ? (
          <p className="text-xs text-muted">
            Aucune fonctionnalité configurée. Les limites vides sont illimitées.
          </p>
        ) : (
          <div className="space-y-2">
            {features.map((feature, index) => (
              <div
                key={index}
                className="grid gap-2 rounded-lg border border-border p-3 sm:grid-cols-[1fr_1.2fr_0.7fr_0.8fr_0.6fr_auto] sm:items-end"
              >
                <div className="space-y-1">
                  <Label htmlFor={`${prefix}-feature-key-${index}`}>Clé</Label>
                  <Input
                    id={`${prefix}-feature-key-${index}`}
                    value={feature.key}
                    onChange={(event) =>
                      updateFeature(index, { key: event.target.value })
                    }
                    placeholder="documents"
                  />
                </div>
                <div className="space-y-1">
                  <Label htmlFor={`${prefix}-feature-label-${index}`}>Libellé</Label>
                  <Input
                    id={`${prefix}-feature-label-${index}`}
                    value={feature.label}
                    onChange={(event) =>
                      updateFeature(index, { label: event.target.value })
                    }
                    placeholder="Documents"
                  />
                </div>
                <div className="space-y-1">
                  <Label htmlFor={`${prefix}-feature-limit-${index}`}>Limite</Label>
                  <Input
                    id={`${prefix}-feature-limit-${index}`}
                    type="number"
                    min="0"
                    step="1"
                    value={feature.limit}
                    onChange={(event) =>
                      updateFeature(index, { limit: event.target.value })
                    }
                    placeholder="Illimité"
                  />
                </div>
                <div className="space-y-1">
                  <Label htmlFor={`${prefix}-feature-unit-${index}`}>Unité</Label>
                  <Input
                    id={`${prefix}-feature-unit-${index}`}
                    value={feature.unit}
                    onChange={(event) =>
                      updateFeature(index, { unit: event.target.value })
                    }
                    placeholder="documents"
                  />
                </div>
                <div className="space-y-1">
                  <Label htmlFor={`${prefix}-feature-sort-${index}`}>Tri</Label>
                  <Input
                    id={`${prefix}-feature-sort-${index}`}
                    type="number"
                    min="0"
                    step="1"
                    value={feature.sort_order}
                    onChange={(event) =>
                      updateFeature(index, { sort_order: event.target.value })
                    }
                  />
                </div>
                <Button
                  type="button"
                  variant="ghost"
                  size="icon"
                  aria-label={`Supprimer la fonctionnalité ${feature.label || index + 1}`}
                  onClick={() => removeFeature(index)}
                >
                  <Trash2 className="h-4 w-4 text-danger" />
                </Button>
              </div>
            ))}
          </div>
        )}
      </div>

      <div className="flex flex-wrap gap-2">
        <Button type="submit" disabled={saving}>
          {saving
            ? "Enregistrement…"
            : submitLabel ?? (mode === "create" ? "Créer l'offre" : "Enregistrer")}
        </Button>
        {onCancel ? (
          <Button type="button" variant="ghost" disabled={saving} onClick={onCancel}>
            Annuler
          </Button>
        ) : null}
      </div>
    </form>
  );
}
