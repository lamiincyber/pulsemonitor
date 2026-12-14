import { ChartLine } from "lucide-react";
import type { ReactNode } from "react";

import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { cn } from "@/lib/utils";

interface ChartCardProps {
  title: string;
  description?: string;
  legend?: { label: string; color: string }[];
  loading?: boolean;
  empty?: boolean;
  className?: string;
  height?: number;
  children: ReactNode;
}

export function ChartCard({ title, description, legend, loading, empty, className, height = 240, children }: ChartCardProps) {
  return (
    <Card className={cn("flex flex-col", className)}>
      <CardHeader>
        <div>
          <CardTitle>{title}</CardTitle>
          {description && <CardDescription>{description}</CardDescription>}
        </div>
        {legend && legend.length > 1 && (
          <div className="flex flex-wrap items-center gap-3 text-xs text-muted">
            {legend.map((item) => (
              <span key={item.label} className="flex items-center gap-1.5">
                <span className="size-2.5 rounded-sm" style={{ background: item.color }} />
                {item.label}
              </span>
            ))}
          </div>
        )}
      </CardHeader>
      <div className="flex-1 px-2 pb-3 pt-4" style={{ minHeight: height }}>
        {loading ? (
          <Skeleton className="mx-3 h-full" style={{ height: height - 16 }} />
        ) : empty ? (
          <div className="grid h-full place-items-center text-center" style={{ height: height - 16 }}>
            <div>
              <ChartLine className="mx-auto mb-2 size-6 text-subtle" />
              <p className="text-sm text-muted">Sem verificações neste período</p>
              <p className="text-xs text-subtle">Os dados aparecem assim que o monitor registrar resultados.</p>
            </div>
          </div>
        ) : (
          <div style={{ height: height - 16 }}>{children}</div>
        )}
      </div>
    </Card>
  );
}
