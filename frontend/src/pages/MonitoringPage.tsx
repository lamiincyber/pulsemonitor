import { Clock, Pause, Play, Radar, RefreshCw } from "lucide-react";
import { Link } from "react-router";

import { DemoBadge } from "@/components/common/DemoBadge";
import { PageHeader } from "@/components/common/PageHeader";
import { SERVICE_STATUS, StatusDot } from "@/components/common/status";
import { EmptyState, ErrorState } from "@/components/common/states";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { useServiceMutations, useServices } from "@/hooks/queries";
import { getErrorMessage } from "@/lib/api";
import { cn, fmt } from "@/lib/utils";
import type { Service, ServiceStatus } from "@/types/api";

const ORDER: ServiceStatus[] = ["down", "degraded", "pending", "up", "paused"];
const RING: Record<ServiceStatus, string> = {
  up: "hover:border-success/40",
  degraded: "border-warning/30 hover:border-warning/60",
  down: "border-danger/40 hover:border-danger/70 shadow-[0_0_30px_-12px_rgb(239_68_68/0.6)]",
  paused: "opacity-70 hover:opacity-100",
  pending: "hover:border-accent/40",
};

function MonitorTile({ service }: { service: Service }) {
  const { check, pause, resume } = useServiceMutations();
  const meta = SERVICE_STATUS[service.status];
  return (
    <Card className={cn("group flex flex-col p-4 transition-all", RING[service.status])}>
      <div className="flex items-start justify-between gap-3">
        <Link to={`/services/${service.id}`} className="min-w-0">
          <p className="flex items-center gap-2 font-medium group-hover:text-violet-200">
            <span className="truncate">{service.name}</span>
            {service.is_demo && <DemoBadge />}
          </p>
          <p className="truncate font-mono text-[11px] text-subtle">{service.url}</p>
        </Link>
        <span className="flex shrink-0 items-center gap-1.5 text-xs font-medium">
          <StatusDot status={service.status} />
          {meta.label}
        </span>
      </div>
      <div className="mt-4 grid grid-cols-3 gap-2 text-xs">
        <div>
          <p className="text-subtle">Resposta</p>
          <p className="mt-0.5 font-medium tabular">{fmt.ms(service.last_response_time_ms)}</p>
        </div>
        <div>
          <p className="text-subtle">HTTP</p>
          <p className="mt-0.5 font-mono font-medium">{service.last_status_code ?? "—"}</p>
        </div>
        <div>
          <p className="text-subtle">Uptime 24h</p>
          <p className="mt-0.5 font-medium tabular">{fmt.percent(service.uptime_24h, 1)}</p>
        </div>
      </div>
      <div className="mt-4 flex items-center justify-between border-t border-border pt-3">
        <span className="inline-flex items-center gap-1.5 text-[11px] text-subtle" title={fmt.dateTime(service.last_checked_at)}>
          <Clock className="size-3" />
          {service.is_demo
            ? `dados demonstrativos · último registro ${fmt.relative(service.last_checked_at)}`
            : service.is_active
              ? `verificado ${fmt.relative(service.last_checked_at)} · a cada ${fmt.interval(service.interval_seconds)}`
              : "monitoramento pausado"}
        </span>
        <div className={cn("flex gap-0.5", service.is_demo && "hidden")}>
          <Button variant="ghost" size="icon-sm" aria-label="Verificar agora" title="Verificar agora"
            loading={check.isPending} onClick={() => check.mutate(service.id)}>
            {!check.isPending && <RefreshCw />}
          </Button>
          {service.is_active ? (
            <Button variant="ghost" size="icon-sm" aria-label="Pausar" title="Pausar" onClick={() => pause.mutate(service.id)}><Pause /></Button>
          ) : (
            <Button variant="ghost" size="icon-sm" aria-label="Retomar" title="Retomar" onClick={() => resume.mutate(service.id)}><Play /></Button>
          )}
        </div>
      </div>
    </Card>
  );
}

export function MonitoringPage() {
  const query = useServices({ page: 1, page_size: 100 });
  const services = [...(query.data?.items ?? [])].sort((a, b) => ORDER.indexOf(a.status) - ORDER.indexOf(b.status));
  const counts = ORDER.map((status) => [status, services.filter((s) => s.status === status).length] as const);

  return (
    <>
      <PageHeader
        title="Monitoramento"
        description="Visão em tempo real de todos os serviços. Problemas aparecem primeiro."
        actions={
          <div className="flex flex-wrap gap-3 text-xs text-muted">
            {counts.filter(([, n]) => n > 0).map(([status, n]) => (
              <span key={status} className="flex items-center gap-1.5">
                <StatusDot status={status} className="size-2 [&>span]:size-2" />
                {n} {SERVICE_STATUS[status].label.toLowerCase()}
              </span>
            ))}
          </div>
        }
      />
      {query.isError ? (
        <ErrorState message={getErrorMessage(query.error)} onRetry={() => query.refetch()} />
      ) : query.isLoading ? (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">{Array.from({ length: 6 }, (_, i) => <Skeleton key={i} className="h-44" />)}</div>
      ) : services.length ? (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {services.map((service) => <MonitorTile key={service.id} service={service} />)}
        </div>
      ) : (
        <Card><EmptyState icon={Radar} title="Nada para monitorar" description="Cadastre um serviço para acompanhá-lo em tempo real." action={<Button asChild><Link to="/services/new">Novo serviço</Link></Button>} /></Card>
      )}
    </>
  );
}
