import { History } from "lucide-react";
import { useState } from "react";

import { Pagination } from "@/components/common/Pagination";
import { CHECK_RESULT, CheckResultBadge } from "@/components/common/status";
import { EmptyState } from "@/components/common/states";
import { NativeSelect } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { useChecks } from "@/hooks/queries";
import { fmt } from "@/lib/utils";
import type { CheckResult, Period } from "@/types/api";

const PAGE_SIZE = 15;

export function ChecksTable({ serviceId, period }: { serviceId: string; period: Period }) {
  const [page, setPage] = useState(1);
  const [result, setResult] = useState<CheckResult | "">("");
  const query = useChecks(serviceId, { page, page_size: PAGE_SIZE, period, result: result || undefined });

  return (
    <div>
      <div className="flex items-center justify-between gap-3 border-b border-border px-5 py-3">
        <p className="text-xs text-muted">
          {query.data ? `${fmt.number(query.data.total)} verificação(ões) no período` : "Carregando…"}
        </p>
        <NativeSelect
          aria-label="Filtrar por resultado"
          className="h-8 w-48 text-xs"
          value={result}
          onChange={(e) => { setResult(e.target.value as CheckResult | ""); setPage(1); }}
        >
          <option value="">Todos os resultados</option>
          {Object.entries(CHECK_RESULT).map(([value, meta]) => (
            <option key={value} value={value}>{meta.label}</option>
          ))}
        </NativeSelect>
      </div>
      {query.isLoading ? (
        <div className="space-y-2 p-5">{Array.from({ length: 6 }, (_, i) => <Skeleton key={i} className="h-9" />)}</div>
      ) : !query.data?.items.length ? (
        <EmptyState icon={History} title="Sem verificações" description="Nenhuma verificação corresponde aos filtros selecionados." />
      ) : (
        <>
          <div className="overflow-x-auto">
            <table className="w-full min-w-[640px] text-sm">
              <thead>
                <tr className="border-b border-border text-left text-[11px] uppercase tracking-wider text-subtle">
                  <th className="px-5 py-2.5 font-medium">Data e hora</th>
                  <th className="px-3 py-2.5 font-medium">Resultado</th>
                  <th className="px-3 py-2.5 text-right font-medium">HTTP</th>
                  <th className="px-3 py-2.5 text-right font-medium">Tempo</th>
                  <th className="px-3 py-2.5 font-medium">Detalhes</th>
                </tr>
              </thead>
              <tbody>
                {query.data.items.map((check) => (
                  <tr key={check.id} className="border-b border-border/60 last:border-0">
                    <td className="whitespace-nowrap px-5 py-2.5 text-muted tabular">
                      {fmt.dateTime(check.checked_at)}
                      {check.is_manual && <span className="ml-2 rounded bg-white/5 px-1.5 py-0.5 text-[10px] text-subtle">manual</span>}
                    </td>
                    <td className="px-3 py-2.5"><CheckResultBadge result={check.result} /></td>
                    <td className="px-3 py-2.5 text-right font-mono text-xs">{check.status_code ?? "—"}</td>
                    <td className="px-3 py-2.5 text-right tabular">{fmt.ms(check.response_time_ms)}</td>
                    <td className="max-w-[360px] truncate px-3 py-2.5 text-xs text-muted" title={check.error_message ?? undefined}>
                      {check.error_message ?? "—"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <Pagination page={page} pageSize={PAGE_SIZE} total={query.data.total} onChange={setPage} />
        </>
      )}
    </div>
  );
}
