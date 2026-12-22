import { AlertTriangle, CheckCircle2, Info, XCircle } from "lucide-react";
import * as React from "react";

import { cn } from "@/lib/utils";

type AlertVariant = "info" | "success" | "warning" | "danger";

const styles: Record<AlertVariant, { wrap: string; icon: React.ReactNode }> = {
  info: { wrap: "border-info/30 bg-info/10 text-foreground", icon: <Info className="h-4 w-4 text-info" /> },
  success: {
    wrap: "border-success/30 bg-success/10 text-foreground",
    icon: <CheckCircle2 className="h-4 w-4 text-success" />,
  },
  warning: {
    wrap: "border-warning/30 bg-warning/10 text-foreground",
    icon: <AlertTriangle className="h-4 w-4 text-warning" />,
  },
  danger: {
    wrap: "border-danger/30 bg-danger/10 text-foreground",
    icon: <XCircle className="h-4 w-4 text-danger" />,
  },
};

export function Alert({
  variant = "info",
  title,
  children,
  className,
}: {
  variant?: AlertVariant;
  title?: string;
  children?: React.ReactNode;
  className?: string;
}) {
  const style = styles[variant];
  return (
    <div className={cn("flex items-start gap-3 rounded-lg border p-3 text-sm", style.wrap, className)}>
      <span className="mt-0.5 shrink-0">{style.icon}</span>
      <div className="space-y-1">
        {title ? <p className="font-medium">{title}</p> : null}
        {children ? <div className="text-muted">{children}</div> : null}
      </div>
    </div>
  );
}
