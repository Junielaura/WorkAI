"use client";

import { Brain, Loader2, TrendingDown, TrendingUp } from "lucide-react";
import { useEffect, useState } from "react";

import { Alert, Badge, Button, Card, CardContent, CardHeader, CardTitle, Input, Label } from "@/components/ui";
import { ApiError, api, type Prediction, type SandboxStats } from "@/lib/api";

export default function IntelligencePage() {
  const [values, setValues] = useState("120, 135, 128, 160, 172");
  const [horizon, setHorizon] = useState("3");
  const [prediction, setPrediction] = useState<Prediction | null>(null);
  const [history, setHistory] = useState<Prediction[]>([]);
  const [stats, setStats] = useState<SandboxStats | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const parsed = () =>
    values
      .split(/[,;\s]+/)
      .map((value) => Number(value.replace(",", ".")))
      .filter((value) => Number.isFinite(value));

  useEffect(() => {
    api.listPredictionHistory().then((result) => setHistory(result.items)).catch(() => undefined);
  }, []);

  async function predict(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const numbers = parsed();
      const result = await api.predict(numbers, Number(horizon) || 3);
      setPrediction(result);
      const saved = await api.listPredictionHistory();
      setHistory(saved.items);
      setStats(await api.sandbox(numbers));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Analyse impossible.");
      setPrediction(null);
      setStats(null);
    } finally {
      setBusy(false);
    }
  }

  const TrendIcon = prediction?.trend === "down" ? TrendingDown : TrendingUp;

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Intelligence</h1>
        <p className="mt-1 text-sm text-muted">
          Prévisions déterministes, détection d&apos;anomalies et bac à sable statistique. Aucune
          donnée n&apos;est envoyée à un fournisseur externe.
        </p>
      </div>

      {error ? <Alert variant="danger">{error}</Alert> : null}

      <Card>
        <CardHeader>
          <CardTitle>Série temporelle</CardTitle>
        </CardHeader>
        <CardContent>
          <form className="grid gap-3 sm:grid-cols-[1fr_140px_auto]" onSubmit={predict}>
            <div>
              <Label htmlFor="series">Valeurs (séparées par des virgules)</Label>
              <Input id="series" value={values} onChange={(e) => setValues(e.target.value)} />
            </div>
            <div>
              <Label htmlFor="horizon">Horizon</Label>
              <Input
                id="horizon"
                type="number"
                min={1}
                max={24}
                value={horizon}
                onChange={(e) => setHorizon(e.target.value)}
              />
            </div>
            <div className="flex items-end">
              <Button type="submit" disabled={busy}>
                {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Brain className="h-4 w-4" />}
                Analyser
              </Button>
            </div>
          </form>
        </CardContent>
      </Card>

      {prediction ? (
        <div className="grid gap-4 md:grid-cols-2">
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <TrendIcon className="h-4 w-4 text-teal" /> Prévision
                <Badge variant={prediction.trend === "up" ? "success" : prediction.trend === "down" ? "warning" : "neutral"}>
                  {prediction.trend === "up" ? "Hausse" : prediction.trend === "down" ? "Baisse" : "Stable"}
                </Badge>
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-2 text-sm">
              <p>
                Prochaines valeurs :{" "}
                <span className="font-medium">{prediction.forecast.join(" · ")}</span>
              </p>
              <p className="text-muted">
                Pente : {prediction.slope} · qualité (R²) : {prediction.r2}
              </p>
              <p className="text-muted">
                Anomalies détectées :{" "}
                {prediction.anomaly_indices.length > 0
                  ? prediction.anomaly_indices.map((index) => `#${index + 1}`).join(", ")
                  : "aucune"}
              </p>
            </CardContent>
          </Card>

          {stats ? (
            <Card>
              <CardHeader>
                <CardTitle>Statistiques</CardTitle>
              </CardHeader>
              <CardContent className="grid grid-cols-2 gap-2 text-sm">
                <span className="text-muted">Moyenne</span>
                <span className="text-right font-medium">{stats.mean}</span>
                <span className="text-muted">Médiane</span>
                <span className="text-right font-medium">{stats.median}</span>
                <span className="text-muted">Minimum</span>
                <span className="text-right font-medium">{stats.min}</span>
                <span className="text-muted">Maximum</span>
                <span className="text-right font-medium">{stats.max}</span>
                <span className="text-muted">Écart-type</span>
                <span className="text-right font-medium">{stats.std_dev}</span>
              </CardContent>
            </Card>
          ) : null}
        </div>
      ) : null}

      <section className="space-y-3" aria-labelledby="prediction-history-heading">
        <div className="flex items-baseline justify-between gap-3">
          <h2 id="prediction-history-heading" className="text-lg font-semibold">Historique des prévisions</h2>
          <span className="text-xs text-muted">Enregistré dans l’organisation courante</span>
        </div>
        {history.length === 0 ? (
          <Card><CardContent className="py-6 text-sm text-muted">Aucune analyse enregistrée.</CardContent></Card>
        ) : (
          <div className="space-y-2">
            {history.map((item) => (
              <Card key={item.id ?? `${item.created_at}-${item.forecast.join(",")}`}>
                <CardContent className="flex flex-wrap items-center justify-between gap-3 py-3 text-sm">
                  <div>
                    <p className="font-medium">{item.values.join(" · ")} → {item.forecast.join(" · ")}</p>
                    <p className="mt-1 text-xs text-muted">
                      Horizon {item.horizon} · tendance {item.trend === "up" ? "hausse" : item.trend === "down" ? "baisse" : "stable"} · R² {item.r2}
                    </p>
                  </div>
                  {item.created_at ? (
                    <time className="text-xs text-muted" dateTime={item.created_at}>
                      {new Date(item.created_at).toLocaleString("fr-FR")}
                    </time>
                  ) : null}
                </CardContent>
              </Card>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
