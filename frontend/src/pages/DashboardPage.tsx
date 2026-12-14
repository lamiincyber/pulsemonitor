import { Activity, CircleCheck, CircleX, Gauge, Plus, Server, TriangleAlert } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router";

import { ChartCard } from "@/components/charts/ChartCard";
import { ComparisonChart } from "@/components/charts/ComparisonChart";
import { AvailabilityChart, CHECKS_LEGEND, ChecksHistoryChart, ResponseTimeChart } from "@/components/charts/TimeSeriesCharts";
import { PageHeader } from "@/components/common/PageHeader";
import { PERIOD_OPTIONS, SegmentedControl } from "@/components/common/SegmentedControl";
import { StatCard } from "@/components/common/StatCard";
import { EmptyState, ErrorState } from "@/components/common/states";
import { ServicesTable } from "@/components/services/ServicesTable";
import { Button } from "@/components/ui/button";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { useDashboard, useServices } from "@/hooks/queries";
import { getErrorMessage } from "@/lib/api";
import { fmt } from "@/lib/utils";
import { useAuth } from "@/providers/AuthProvider";
import { PERIOD_BUCKET_SECONDS, type Period } from "@/types/api";

function greeting() {
  const hour = new Date().getHours();
  return hour < 12 ? "Bom dia" : hour < 18 ? "Boa tarde" : "Boa noite";
}

export function DashboardPage() {
  const { user } = useAuth();
  const [period, setPeriod] = useState<Period>("24h");
  const dashboard = useDashboard(period);
  const services = useServices({ page: 1, page_size: 8 });
  const summary = dashboard.data;
  const bucket = PERIOD_BUCKET_SECONDS[period];
  const noData = !summary?.series.length;

  const newServiceButton = (
    <Button asChild>
      <Link to="/services/new"><Plus /> Novo serviço</Link>
    </Button>
  );

  if (dashboard.isError) {
    return <ErrorState message={getErrorMessage(dashboard.error)} onRetry={() => dashboard.refetch()} />;
  }

  if (summary && summary.total_services === 0) {
    return (
      <>
        <PageHeader title={`${greeting()}, ${user?.full_name.split(" ")[0]}`} description="Visão geral da disponibilidade e desempenho dos seus serviços." />
        <Card className="bg-grid">
          <EmptyState
            icon={Activity}
            title="Nenhum serviço monitorado ainda"
            description="Cadastre a URL de uma API ou site. O PulseMonitor passa a verificá-la automaticamente e este painel ganha vida com dados reais."
            action={newServiceButton}
          />
        </Card>
      </>
    );
  }

  const active = summary ? summary.total_services - summary.paused : 0;

  return (
    <>
      <PageHeader
        title={`${greeting()}, ${user?.full_name.split(" ")[0] ?? ""}`}
        description="Visão geral da disponibilidade e desempenho dos seus serviços."
        actions={
          <>
            <SegmentedControl ariaLabel="Período" value={period} options={PERIOD_OPTIONS} onChange={setPeriod} />
            {newServiceButton}
          </>
        }
      />

      <div className="grid grid-cols-2 gap-3 md:grid-cols-3 2xl:grid-cols-6">
        <StatCard label="APIs monitoradas" icon={Server} accent="primary" loading={!summary} value={summary?.total_services}
          hint={summary ? `${summary.paused} pausada(s)` : undefined} />
        <StatCard label="Online" icon={CircleCheck} accent="success" loading={!summary}
          value={<span className="text-success">{summary?.online}</span>}
          hint={summary ? `de ${active} ativo(s)` : undefined} />
        <StatCard label="Offline" icon={CircleX} accent="danger" loading={!summary}
          value={<span className={summary?.offline ? "text-danger" : undefined}>{summary?.offline}</span>}
          hint={summary?.degraded ? `${summary.degraded} instável(is)` : "nenhum instável"} />
        <StatCard label="Disponibilidade" icon={Activity} accent="info" loading={!summary}
          value={fmt.percent(summary?.avg_availability)} hint="média por serviço" />
        <StatCard label="Tempo médio" icon={Gauge} accent="warning" loading={!summary}
          value={fmt.ms(summary?.avg_response_ms)} hint="respostas bem-sucedidas" />
        <StatCard label="Incidentes ativos" icon={TriangleAlert} accent={summary?.active_incidents ? "danger" : "neutral"} loading={!summary}
          value={summary?.active_incidents}
          hint={<Link to="/incidents" className="hover:text-foreground">ver incidentes →</Link>} />
      </div>

      <div className="mt-6 grid gap-4 xl:grid-cols-2">
        <ChartCard title="Disponibilidade ao longo do tempo" description="Percentual de verificações bem-sucedidas por intervalo" loading={dashboard.isLoading} empty={noData}>
          <AvailabilityChart data={summary?.series ?? []} bucketSeconds={bucket} />
        </ChartCard>
        <ChartCard title="Tempo de resposta" description="Latência média das respostas bem-sucedidas" loading={dashboard.isLoading} empty={!summary?.series.some((p) => p.avg_response_ms != null)}>
          <ResponseTimeChart data={summary?.series ?? []} bucketSeconds={bucket} />
        </ChartCard>
        <ChartCard title="Histórico de verificações" description="Volume de verificações e falhas por intervalo" legend={CHECKS_LEGEND} loading={dashboard.isLoading} empty={noData}>
          <ChecksHistoryChart data={summary?.series ?? []} bucketSeconds={bucket} />
        </ChartCard>
        <ChartCard title="Comparação entre serviços" description="Disponibilidade no período (piores primeiro)" loading={dashboard.isLoading}
          empty={!summary?.comparison.some((c) => c.availability != null)}>
          <ComparisonChart data={summary?.comparison ?? []} />
        </ChartCard>
      </div>

      <Card className="mt-6">
        <CardHeader className="pb-4">
          <div>
            <CardTitle>Serviços monitorados</CardTitle>
            <CardDescription>Status atual e última verificação de cada serviço</CardDescription>
          </div>
          <Button variant="ghost" size="sm" asChild>
            <Link to="/services">Ver todos</Link>
          </Button>
        </CardHeader>
        {services.isLoading ? (
          <div className="space-y-2 p-5">{Array.from({ length: 4 }, (_, i) => <Skeleton key={i} className="h-12" />)}</div>
        ) : (
          <ServicesTable services={services.data?.items ?? []} compact />
        )}
      </Card>
    </>
  );
}
