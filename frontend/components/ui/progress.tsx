import { cn } from "@/lib/utils";

export function Progress({
  value,
  className,
  tone = "blue",
}: {
  value: number;
  className?: string;
  tone?: "blue" | "teal" | "violet" | "warning" | "danger";
}) {
  const clamped = Math.max(0, Math.min(100, value));
  const tones: Record<string, string> = {
    blue: "bg-blue",
    teal: "bg-teal",
    violet: "bg-violet",
    warning: "bg-warning",
    danger: "bg-danger",
  };
  return (
    <div
      className={cn("h-2 w-full overflow-hidden rounded-full bg-border/60", className)}
      role="progressbar"
      aria-valuenow={clamped}
      aria-valuemin={0}
      aria-valuemax={100}
    >
      <div className={cn("h-full rounded-full transition-all", tones[tone])} style={{ width: `${clamped}%` }} />
    </div>
  );
}
