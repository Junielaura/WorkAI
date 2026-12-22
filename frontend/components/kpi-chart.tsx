"use client";

import { useId, useState } from "react";

type Point = { label: string; value: number };

function format(value: number): string {
  return new Intl.NumberFormat("fr-FR", { maximumFractionDigits: 2 }).format(value);
}

export function KpiChart({ points, unit }: { points: Point[]; unit?: string | null }) {
  const [active, setActive] = useState<number | null>(null);
  const gradientId = useId();

  if (points.length === 0) return null;

  const width = 560;
  const height = 170;
  const padding = { top: 16, right: 16, bottom: 34, left: 54 };
  const plotWidth = width - padding.left - padding.right;
  const plotHeight = height - padding.top - padding.bottom;
  const values = points.map((point) => point.value);
  const rawMin = Math.min(0, ...values);
  const rawMax = Math.max(0, ...values);
  const span = rawMax - rawMin || 1;
  const x = (index: number) =>
    padding.left +
    (points.length === 1 ? plotWidth / 2 : (index / (points.length - 1)) * plotWidth);
  const y = (value: number) =>
    padding.top + plotHeight - ((value - rawMin) / span) * plotHeight;

  const line = points.map((point, index) => `${x(index)},${y(point.value)}`).join(" ");
  const area = `${padding.left},${y(rawMin)} ${line} ${x(points.length - 1)},${y(rawMin)}`;
  const selected = active !== null ? points[active] : null;

  return (
    <div className="space-y-2 pt-1">
      <div className="relative overflow-hidden rounded-lg border border-border/60 bg-background/60">
        <svg
          viewBox={`0 0 ${width} ${height}`}
          className="h-auto w-full text-teal"
          role="img"
          aria-label={`Évolution de l'indicateur sur ${points.length} période(s)`}
          onMouseLeave={() => setActive(null)}
        >
          <defs>
            <linearGradient id={gradientId} x1="0" x2="0" y1="0" y2="1">
              <stop offset="0%" stopColor="currentColor" stopOpacity="0.28" />
              <stop offset="100%" stopColor="currentColor" stopOpacity="0.02" />
            </linearGradient>
          </defs>
          {[0, 0.5, 1].map((ratio) => {
            const gridY = padding.top + plotHeight * ratio;
            return (
              <line
                key={ratio}
                x1={padding.left}
                x2={width - padding.right}
                y1={gridY}
                y2={gridY}
                className="stroke-border"
                strokeDasharray="3 5"
              />
            );
          })}
          <line
            x1={padding.left}
            x2={width - padding.right}
            y1={y(rawMin)}
            y2={y(rawMin)}
            className="stroke-border"
          />
          {points.length > 1 ? (
            <>
              <polygon points={area} fill={`url(#${gradientId})`} />
              <polyline
                points={line}
                fill="none"
                stroke="currentColor"
                strokeWidth="2.5"
                strokeLinejoin="round"
                strokeLinecap="round"
              />
            </>
          ) : null}
          {points.map((point, index) => (
            <g
              key={`${point.label}-${index}`}
              tabIndex={0}
              role="button"
              aria-label={`${point.label} : ${format(point.value)} ${unit ?? ""}`}
              onMouseEnter={() => setActive(index)}
              onFocus={() => setActive(index)}
              onBlur={() => setActive(null)}
              className="cursor-pointer outline-none"
            >
              <circle
                cx={x(index)}
                cy={y(point.value)}
                r={active === index ? 6 : 4}
                className="fill-surface stroke-teal"
                strokeWidth="2.5"
              />
              <circle cx={x(index)} cy={y(point.value)} r="14" fill="transparent" />
              <title>{`${point.label} : ${format(point.value)} ${unit ?? ""}`}</title>
            </g>
          ))}
          <text x={padding.left} y={height - 10} className="fill-muted text-[11px]">
            {points[0].label}
          </text>
          <text
            x={width - padding.right}
            y={height - 10}
            textAnchor="end"
            className="fill-muted text-[11px]"
          >
            {points[points.length - 1].label}
          </text>
        </svg>
        <div className="flex min-h-8 items-center justify-between border-t border-border/60 px-3 py-1.5 text-xs">
          <span className="text-muted">
            {selected ? selected.label : "Survolez ou sélectionnez un point"}
          </span>
          <span className="font-semibold">
            {selected ? `${format(selected.value)} ${unit ?? ""}` : ""}
          </span>
        </div>
      </div>
      <details className="text-xs text-muted">
        <summary className="cursor-pointer">Voir les valeurs</summary>
        <ul className="mt-1 grid gap-1 sm:grid-cols-2">
          {points.map((point) => (
            <li key={point.label} className="flex justify-between gap-2">
              <span className="truncate">{point.label}</span>
              <span className="font-medium text-foreground">{format(point.value)}</span>
            </li>
          ))}
        </ul>
      </details>
    </div>
  );
}
