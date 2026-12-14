import { Download, FileBarChart } from "lucide-react";
import { useState } from "react";

import { DemoBadge } from "@/components/common/DemoBadge";
import { ChartCard } from "@/components/charts/ChartCard";
import { ComparisonChart } from "@/components/charts/ComparisonChart";
import { PageHeader } from "@/components/common/PageHeader";
import { PERIOD_OPTIONS, SegmentedControl } from "@/components/common/SegmentedControl";
import { EmptyState, ErrorState } from "@/components/common/states";
import { Button } from "@/components/ui/button";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { useDashboard } from "@/hooks/queries";
import { getErrorMessage } from "@/lib/api";
import { cn, fmt } from "@/lib/utils";
import type { Period, ServiceComparison } from "@/types/api";

const SLA_TARGET = 99.9;

function downloadCsv(rows: ServiceComparison[], period: Period) {
  const header = ["servico", "disponibilidade_percentual", "tempo_medio_ms", "verificacoes", "meta_sla_atingida"];
  const escape = (value: string) => `"${value.replaceAll('"', '""')}"`;
  const lines = rows.map((r) =>
    [escape(r.name), r.availability ?? "", r.avg_response_ms ?? "", r.checks, r.availability == null ? "" : r.availability >= SLA_TARGET ? "sim" : "nao"].join(","),
  );
  const blob = new Blob([[header.join(","), ...lines].join("\n")], { type: "text/csv;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = `pulsemonitor-relatorio-${period}-${new Date().toISOString().slice(0, 10)}.csv`;
  link.click();
  URL.revokeObjectURL(url);
}

export function ReportsPage() {
  const [period, setPeriod] = useState<Period>("7d");
  const query = useDashboard(period);
  const rows = [...(query.data?.comparison ?? [])].sort((a, b) => (a.availability ?? 101) - (b.availability ?? 101));
  const measured = rows.filter((r) => r.availability != null);
  const meetingSla = measured.filter((r) => (r.availability ?? 0) >= SLA_TARGET).length;

  return (
    <>
      <PageHeader
        title="Relatórios"
        description={`Disponibilidade e desempenho por serviço, comparados à meta de SLA de ${SLA_TARGET}%.`}
        actions={
          <>
            <SegmentedControl ariaLabel="Período" value={period} options={PERIOD_OPTIONS} onChange={setPeriod} />
            <Button variant="secondary" disabled={!rows.length} onClick={() => downloadCsv(rows, period)}><Download /> Exportar CSV</Button>
          </>
        }
      />
      {query.isError ? (
        <ErrorState message={getErrorMessage(query.error)} onRetry={() => query.refetch()} />
      ) : query.isLoading ? (
        <Skeleton className="h-96" />
      ) : !rows.length ? (
        <Card><EmptyState icon={FileBarChart} title="Sem dados para relatório" description="Cadastre serviços e aguarde as primeiras verificações." /></Card>
      ) : (
        <div className="grid gap-4 xl:grid-cols-[1fr_1.2fr]">
          <ChartCard title="Disponibilidade por serviço" description="Piores primeiro" empty={!measured.length} height={Math.max(240, measured.slice(0, 8).length * 44)}>
            <ComparisonChart data={rows} />
          </ChartCard>
          <Card>
            <CardHeader className="pb-4">
              <div>
                <CardTitle>Resumo do período</CardTitle>
                <CardDescription>{meetingSla} de {measured.length} serviço(s) com dados atingiram a meta de {SLA_TARGET}%.</CardDescription>
              </div>
            </CardHeader>
            <div className="overflow-x-auto">
              <table className="w-full min-w-[520px] text-sm">
                <thead>
                  <tr className="border-y border-border text-left text-[11px] uppercase tracking-wider text-subtle">
                    <th className="px-5 py-2.5 font-medium">Serviço</th>
                    <th className="px-3 py-2.5 text-right font-medium">Disponib.</th>
                    <th className="px-3 py-2.5 text-right font-medium">Tempo médio</th>
                    <th className="px-3 py-2.5 text-right font-medium">Verificações</th>
                    <th className="px-5 py-2.5 text-right font-medium">SLA</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((r) => {
                    const ok = r.availability != null && r.availability >= SLA_TARGET;
                    return (
                      <tr key={r.service_id} className="border-b border-border/60 last:border-0">
                        <td className="px-5 py-2.5 font-medium">
                          <span className="flex items-center gap-2">{r.name}{r.is_demo && <DemoBadge />}</span>
                        </td>
                        <td className="px-3 py-2.5 text-right tabular">{fmt.percent(r.availability, 3)}</td>
                        <td className="px-3 py-2.5 text-right tabular">{fmt.ms(r.avg_response_ms)}</td>
                        <td className="px-3 py-2.5 text-right tabular">{fmt.number(r.checks)}</td>
                        <td className="px-5 py-2.5 text-right">
                          {r.availability == null ? (
                            <span className="text-xs text-subtle">sem dados</span>
                          ) : (
                            <span className={cn("text-xs font-medium", ok ? "text-success" : "text-danger")}>{ok ? "✓ atingido" : "✗ abaixo"}</span>
                          )}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </Card>
        </div>
      )}
    </>
  );
}
