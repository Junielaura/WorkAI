import Link from "next/link";

import { cn } from "@/lib/utils";

export function Brand({ className, href = "/" }: { className?: string; href?: string }) {
  return (
    <Link href={href} className={cn("flex items-center gap-2.5", className)}>
      <span className="grid h-9 w-9 place-items-center rounded-xl bg-primary text-white shadow-sm">
        <svg viewBox="0 0 24 24" className="h-5 w-5" fill="none" aria-hidden="true">
          <path
            d="M12 3l1.9 4.6L18.5 9l-4.6 1.9L12 15.5l-1.9-4.6L5.5 9l4.6-1.4L12 3z"
            fill="currentColor"
            opacity="0.95"
          />
          <circle cx="17.5" cy="16.5" r="2" fill="rgb(var(--sw-teal))" />
        </svg>
      </span>
      <span className="text-[15px] font-semibold tracking-tight text-foreground">
        SmartWork <span className="text-blue">AI</span>
      </span>
    </Link>
  );
}
