import { CircleAlert, CircleCheck, CircleHelp, TriangleAlert } from "lucide-react";
import { useParams } from "react-router";

import { LogoMark } from "@/components/common/Logo";
import { IncidentStatusBadge, ServiceStatusBadge } from "@/components/common/status";
import { UptimeBars } from "@/components/common/UptimeBars";
import { Card } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { TooltipProvider } from "@/components/ui/tooltip";
import { usePublicStatus } from "@/hooks/queries";
import { cn, fmt } from "@/lib/utils";
import type { PublicStatusPage as Page } from "@/types/api";

const OVERALL: Record<Page["overall_status"], { label: string; icon: typeof CircleCheck; className: string }> = {
  operational: { label: "Todos os sistemas operacionais", icon: CircleCheck, className: "border-success/30 bg-success/10 text-success" },
  degraded: { label: "Alguns serviços estão instáveis", icon: TriangleAlert, className: "border-warning/30 bg-warning/10 text-warning" },
  outage: { label: "Indisponibilidade em andamento", icon: CircleAlert, className: "border-danger/30 bg-danger/10 text-danger" },
  unknown: { label: "Aguardando as primeiras verificações", icon: CircleHelp, className: "border-border bg-card text-muted" },
};

export function PublicStatusPage() {
  const { slug = "" } = useParams();
  const { data, isLoading, isError } = usePublicStatus(slug);

  if (isError) {
    return (
      <div className="grid min-h-dvh place-items-center px-6 text-center">
        <div>
          <LogoMark className="mx-auto mb-4" />
          <h1 className="text-lg font-semibold">Status page não encontrada</h1>
          <p className="mt-1 text-sm text-muted">Verifique o endereço informado.</p>
        </div>
      </div>
    );
  }

  const overall = data ? OVERALL[data.overall_status] : null;

  return (
    <TooltipProvider>
      <div className="min-h-dvh">
        <div className="pointer-events-none absolute inset-x-0 top-0 h-80 bg-gradient-to-b from-primary/10 to-transparent" />
        <div className="relative mx-auto max-w-3xl px-5 py-12">
          <header className="mb-10 flex items-center gap-3">
            <LogoMark />
            <h1 className="text-xl font-semibold tracking-tight">{data?.title ?? "Status"}</h1>
          </header>

          {isLoading || !data || !overall ? (
            <div className="space-y-4"><Skeleton className="h-20" /><Skeleton className="h-64" /></div>
          ) : (
            <>
              <div className={cn("flex items-center gap-3 rounded-xl border px-5 py-4 text-base font-medium", overall.className)}>
                <overall.icon className="size-5" /> {overall.label}
              </div>

              {data.active_incidents.length > 0 && (
                <section className="mt-8">
                  <h2 className="mb-3 text-sm font-semibold">Incidentes em andamento</h2>
                  <div className="space-y-2">
                    {data.active_incidents.map((incident) => (
                      <Card key={`${incident.service_name}-${incident.started_at}`} className="border-danger/30 p-4">
                        <div className="flex flex-wrap items-center gap-2">
                          <p className="font-medium">{incident.title}</p>
                          <IncidentStatusBadge status={incident.status} />
                        </div>
                        <p className="mt-1 text-xs text-muted">Desde {fmt.dateTime(incident.started_at)}</p>
                      </Card>
                    ))}
                  </div>
                </section>
              )}

              <section className="mt-8">
                <div className="mb-3 flex items-end justify-between">
                  <h2 className="text-sm font-semibold">Serviços</h2>
                  <span className="text-xs text-subtle">Últimos 30 dias</span>
                </div>
                <Card className="divide-y divide-border">
                  {data.services.length ? data.services.map((service) => (
                    <div key={service.name} className="p-5">
                      <div className="mb-3 flex items-center justify-between gap-3">
                        <div className="min-w-0">
                          <p className="truncate font-medium">{service.name}</p>
                          {service.description && <p className="truncate text-xs text-muted">{service.description}</p>}
                        </div>
                        <ServiceStatusBadge status={service.status} />
                      </div>
                      <UptimeBars days={service.history} />
                      <div className="mt-2 flex justify-between text-[11px] text-subtle">
                        <span>30 dias atrás</span>
                        <span className="font-medium text-muted">{fmt.percent(service.uptime_30d)} de disponibilidade</span>
                        <span>Hoje</span>
                      </div>
                    </div>
                  )) : (
                    <p className="p-8 text-center text-sm text-muted">Nenhum serviço público configurado.</p>
                  )}
                </Card>
              </section>

              {data.recent_incidents.length > 0 && (
                <section className="mt-8">
                  <h2 className="mb-3 text-sm font-semibold">Histórico recente</h2>
                  <Card className="divide-y divide-border">
                    {data.recent_incidents.map((incident) => (
                      <div key={`${incident.service_name}-${incident.started_at}`} className="flex items-center justify-between gap-3 px-5 py-3 text-sm">
                        <div className="min-w-0">
                          <p className="truncate">{incident.title}</p>
                          <p className="text-xs text-subtle">{fmt.dateTime(incident.started_at)} → {fmt.dateTime(incident.resolved_at)}</p>
                        </div>
                        <IncidentStatusBadge status={incident.status} />
                      </div>
                    ))}
                  </Card>
                </section>
              )}

              <footer className="mt-12 text-center text-xs text-subtle">
                Atualizado {fmt.relative(data.generated_at)} · Monitorado com PulseMonitor
              </footer>
            </>
          )}
        </div>
      </div>
    </TooltipProvider>
  );
}
