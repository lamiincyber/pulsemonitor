import { Activity, ArrowDown, ArrowLeft, ArrowUp, Gauge, Hash, Pause, Pencil, Play, RefreshCw, Timer, Trash2, TriangleAlert, XCircle } from "lucide-react";
import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router";

import { DEMO_HINT, DemoBadge } from "@/components/common/DemoBadge";
import { ChartCard } from "@/components/charts/ChartCard";
import { AvailabilityChart, CHECKS_LEGEND, ChecksHistoryChart, ResponseTimeChart } from "@/components/charts/TimeSeriesCharts";
import { IncidentList } from "@/components/incidents/IncidentList";
import { PageHeader } from "@/components/common/PageHeader";
import { PERIOD_OPTIONS, SegmentedControl } from "@/components/common/SegmentedControl";
import { StatCard } from "@/components/common/StatCard";
import { ServiceStatusBadge, StatusDot } from "@/components/common/status";
import { ErrorState } from "@/components/common/states";
import { ChecksTable } from "@/components/services/ChecksTable";
import { DeleteServiceDialog } from "@/components/services/ServiceActions";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { useIncidents, useService, useServiceMetrics, useServiceMutations } from "@/hooks/queries";
import { getErrorMessage } from "@/lib/api";
import { cn, fmt } from "@/lib/utils";
import { PERIOD_BUCKET_SECONDS, type Period } from "@/types/api";

type Tab = "checks" | "incidents";

export function ServiceDetailPage() {
  const { id = "" } = useParams();
  const navigate = useNavigate();
  const [period, setPeriod] = useState<Period>("24h");
  const [tab, setTab] = useState<Tab>("checks");
  const [deleteOpen, setDeleteOpen] = useState(false);
  const service = useService(id);
  const metrics = useServiceMetrics(id, period);
  const incidents = useIncidents({ page: 1, page_size: 20, service_id: id });
  const { check, pause, resume } = useServiceMutations();

  if (service.isError) {
    return <ErrorState message={getErrorMessage(service.error)} onRetry={() => navigate("/services")} />;
  }
  if (!service.data) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-16 w-1/2" />
        <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">{Array.from({ length: 8 }, (_, i) => <Skeleton key={i} className="h-24" />)}</div>
        <Skeleton className="h-72" />
      </div>
    );
  }

  const s = service.data;
  const m = metrics.data;
  const bucket = PERIOD_BUCKET_SECONDS[period];
  const empty = !m?.series.length;

  return (
    <>
      <PageHeader
        eyebrow={
          <Link to="/services" className="inline-flex items-center gap-1.5 text-xs text-muted hover:text-foreground">
            <ArrowLeft className="size-3.5" /> Meus serviços
          </Link>
        }
        title={s.name}
        description={
          <span className="flex flex-wrap items-center gap-x-3 gap-y-1">
            <ServiceStatusBadge status={s.status} />
            {s.is_demo && <DemoBadge />}
            <span className="font-mono text-xs"><span className="text-subtle">{s.http_method}</span> {s.url}</span>
          </span>
        }
        actions={
          <>
            {s.is_demo ? (
              <span className="text-xs text-subtle" title={DEMO_HINT}>Somente leitura (dados demonstrativos)</span>
            ) : (
              <>
                <Button variant="secondary" size="sm" loading={check.isPending} onClick={() => check.mutate(s.id)}>
                  <RefreshCw /> Verificar agora
                </Button>
                {s.is_active ? (
                  <Button variant="secondary" size="sm" onClick={() => pause.mutate(s.id)} loading={pause.isPending}><Pause /> Pausar</Button>
                ) : (
                  <Button variant="secondary" size="sm" onClick={() => resume.mutate(s.id)} loading={resume.isPending}><Play /> Retomar</Button>
                )}
                <Button variant="secondary" size="sm" asChild>
                  <Link to={`/services/${s.id}/edit`}><Pencil /> Editar</Link>
                </Button>
              </>
            )}
            <Button variant="danger-ghost" size="icon-sm" aria-label="Excluir serviço" onClick={() => setDeleteOpen(true)}>
              <Trash2 />
            </Button>
          </>
        }
      />
      <DeleteServiceDialog service={s} open={deleteOpen} onOpenChange={setDeleteOpen} onDeleted={() => navigate("/services")} />

      <Card className="mb-6 grid grid-cols-2 divide-border text-sm sm:grid-cols-4 sm:divide-x">
        {[
          ["Última verificação", fmt.relative(s.last_checked_at), fmt.dateTime(s.last_checked_at)],
          ["Próxima verificação", s.is_demo ? "não verificado (demo)" : s.is_active ? fmt.relative(s.next_check_at) : "pausado", fmt.dateTime(s.next_check_at)],
          ["Intervalo / timeout", `${fmt.interval(s.interval_seconds)} / ${s.timeout_seconds}s`, undefined],
          ["Status esperado", s.expected_status_code ? `HTTP ${s.expected_status_code}` : "2xx ou 3xx", undefined],
        ].map(([label, value, title]) => (
          <div key={label} className="px-5 py-3.5" title={title}>
            <p className="text-[11px] uppercase tracking-wider text-subtle">{label}</p>
            <p className="mt-1 font-medium">{value}</p>
          </div>
        ))}
      </Card>
      {s.description && <p className="-mt-2 mb-6 text-sm text-muted">{s.description}</p>}

      <div className="mb-4 flex items-center justify-between gap-3">
        <h2 className="text-sm font-semibold">Métricas do período</h2>
        <SegmentedControl ariaLabel="Período" value={period} options={PERIOD_OPTIONS} onChange={setPeriod} />
      </div>

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <StatCard label="Disponibilidade" icon={Activity} accent="success" loading={!m} value={fmt.percent(m?.availability)}
          hint={m?.excluded_checks ? `${m.excluded_checks} falha(s) do monitor desconsiderada(s)` : "sobre verificações válidas"} />
        <StatCard label="Tempo médio" icon={Gauge} accent="info" loading={!m} value={fmt.ms(m?.avg_response_ms)} hint={`p95: ${fmt.ms(m?.p95_response_ms)}`} />
        <StatCard label="Menor tempo" icon={ArrowDown} accent="neutral" loading={!m} value={fmt.ms(m?.min_response_ms)} />
        <StatCard label="Maior tempo" icon={ArrowUp} accent="warning" loading={!m} value={fmt.ms(m?.max_response_ms)} />
        <StatCard label="Verificações" icon={Hash} accent="primary" loading={!m} value={fmt.number(m?.total_checks)} hint={`${fmt.number(m?.successful_checks)} com sucesso`} />
        <StatCard label="Falhas" icon={XCircle} accent={m?.failed_checks ? "danger" : "neutral"} loading={!m} value={fmt.number(m?.failed_checks)} />
        <StatCard label="Incidentes" icon={TriangleAlert} accent={m?.incidents ? "danger" : "neutral"} loading={!m} value={fmt.number(m?.incidents)} hint="iniciados no período" />
        <StatCard label="Falhas seguidas" icon={Timer} accent={s.consecutive_failures ? "warning" : "neutral"} value={s.consecutive_failures}
          hint={<span className="inline-flex items-center gap-1.5"><StatusDot status={s.status} className="size-1.5 [&>span]:size-1.5" /> agora</span>} />
      </div>

      <div className="mt-6 grid gap-4 xl:grid-cols-3">
        <ChartCard className="xl:col-span-2" title="Latência" description="Tempo médio de resposta por intervalo" loading={metrics.isLoading} empty={!m?.series.some((p) => p.avg_response_ms != null)} height={260}>
          <ResponseTimeChart data={m?.series ?? []} bucketSeconds={bucket} />
        </ChartCard>
        <ChartCard title="Disponibilidade" description="Por intervalo" loading={metrics.isLoading} empty={empty} height={260}>
          <AvailabilityChart data={m?.series ?? []} bucketSeconds={bucket} />
        </ChartCard>
        <ChartCard className="xl:col-span-3" title="Histórico de status" description="Verificações sem falha e com falha por intervalo" legend={CHECKS_LEGEND} loading={metrics.isLoading} empty={empty} height={200}>
          <ChecksHistoryChart data={m?.series ?? []} bucketSeconds={bucket} />
        </ChartCard>
      </div>

      <Card className="mt-6 overflow-hidden">
        <div className="flex gap-1 border-b border-border px-3" role="tablist">
          {([["checks", "Histórico de verificações"], ["incidents", `Incidentes (${incidents.data?.total ?? 0})`]] as const).map(([value, label]) => (
            <button
              key={value}
              role="tab"
              aria-selected={tab === value}
              onClick={() => setTab(value)}
              className={cn(
                "relative cursor-pointer px-3 py-3.5 text-sm font-medium transition-colors",
                tab === value ? "text-foreground after:absolute after:inset-x-3 after:bottom-0 after:h-0.5 after:rounded-full after:bg-primary" : "text-muted hover:text-foreground",
              )}
            >
              {label}
            </button>
          ))}
        </div>
        {tab === "checks" ? (
          <ChecksTable serviceId={s.id} period={period} />
        ) : (
          <IncidentList incidents={incidents.data?.items ?? []} showService={false} />
        )}
      </Card>
    </>
  );
}
