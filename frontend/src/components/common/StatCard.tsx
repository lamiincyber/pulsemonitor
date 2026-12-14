import type { LucideIcon } from "lucide-react";
import type { ReactNode } from "react";

import { Skeleton } from "@/components/ui/skeleton";
import { cn } from "@/lib/utils";

type Accent = "primary" | "success" | "danger" | "warning" | "info" | "neutral";

const ACCENTS: Record<Accent, string> = {
  primary: "text-violet-300 bg-primary/12 ring-primary/25",
  success: "text-success bg-success/10 ring-success/20",
  danger: "text-danger bg-danger/10 ring-danger/20",
  warning: "text-warning bg-warning/10 ring-warning/20",
  info: "text-accent bg-accent/10 ring-accent/20",
  neutral: "text-muted bg-white/5 ring-white/10",
};

interface StatCardProps {
  label: string;
  value: ReactNode;
  icon: LucideIcon;
  accent?: Accent;
  hint?: ReactNode;
  loading?: boolean;
}

export function StatCard({ label, value, icon: Icon, accent = "primary", hint, loading }: StatCardProps) {
  return (
    <div className="group relative overflow-hidden rounded-xl border border-border bg-card p-4 shadow-card transition-colors hover:border-border-strong">
      <div className="flex items-center justify-between">
        <span className="truncate pr-2 text-xs font-medium uppercase tracking-wider text-muted">{label}</span>
        <span className={cn("grid size-8 place-items-center rounded-lg ring-1 ring-inset", ACCENTS[accent])}>
          <Icon className="size-4" />
        </span>
      </div>
      {loading ? (
        <Skeleton className="mt-3 h-8 w-24" />
      ) : (
        <div className="mt-3 text-2xl font-semibold tracking-tight tabular">{value}</div>
      )}
      {hint && <div className="mt-1 text-xs text-subtle">{hint}</div>}
    </div>
  );
}
