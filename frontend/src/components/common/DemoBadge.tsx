import { FlaskConical } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";

export const DEMO_HINT =
  "Dado demonstrativo: gerado por scripts de seed, não é monitorado de verdade e não pode ser editado. Remova com “python -m app.demo remove”.";

/** Marks demonstration data (services with is_demo = true) wherever a service is listed. */
export function DemoBadge({ className }: { className?: string }) {
  return (
    <Badge tone="info" title={DEMO_HINT} aria-label="Dado demonstrativo" className={cn("px-1.5 py-0 text-[10px] uppercase tracking-wide", className)}>
      <FlaskConical /> Demo
    </Badge>
  );
}
