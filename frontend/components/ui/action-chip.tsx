import { Plus } from "lucide-react";
import * as React from "react";

import { cn } from "@/lib/utils";

export interface ActionChipProps
  extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  icon?: React.ReactNode;
}

export const ActionChip = React.forwardRef<HTMLButtonElement, ActionChipProps>(
  ({ className, children, icon, type = "button", ...props }, ref) => (
    <button
      ref={ref}
      type={type}
      className={cn(
        "inline-flex h-8 items-center gap-1.5 rounded-full border border-dashed border-border bg-surface px-3 text-xs font-medium text-muted transition-colors hover:border-blue hover:text-blue focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue focus-visible:ring-offset-2 focus-visible:ring-offset-background disabled:pointer-events-none disabled:opacity-50",
        className,
      )}
      {...props}
    >
      {icon ?? <Plus aria-hidden="true" className="h-3.5 w-3.5" />}
      {children}
    </button>
  ),
);
ActionChip.displayName = "ActionChip";
