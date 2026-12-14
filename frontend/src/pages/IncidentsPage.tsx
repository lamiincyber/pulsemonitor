import { useState } from "react";

import { IncidentList } from "@/components/incidents/IncidentList";
import { PageHeader } from "@/components/common/PageHeader";
import { Pagination } from "@/components/common/Pagination";
import { SegmentedControl } from "@/components/common/SegmentedControl";
import { ErrorState } from "@/components/common/states";
import { Card } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { useIncidents } from "@/hooks/queries";
import { getErrorMessage } from "@/lib/api";
import type { IncidentStatus } from "@/types/api";

type Filter = "open" | "all" | IncidentStatus;
const FILTERS: { value: Filter; label: string }[] = [
  { value: "all", label: "Todos" },
  { value: "open", label: "Em aberto" },
  { value: "investigating", label: "Investigando" },
  { value: "identified", label: "Identificados" },
  { value: "resolved", label: "Resolvidos" },
];
const PAGE_SIZE = 15;

export function IncidentsPage() {
  const [filter, setFilter] = useState<Filter>("all");
  const [page, setPage] = useState(1);
  const query = useIncidents({
    page,
    page_size: PAGE_SIZE,
    only_open: filter === "open" || undefined,
    status: filter === "open" || filter === "all" ? undefined : filter,
  });

  return (
    <>
      <PageHeader
        title="Incidentes"
        description="Abertos automaticamente após falhas consecutivas e resolvidos quando o serviço se recupera."
        actions={<SegmentedControl ariaLabel="Filtrar incidentes" value={filter} options={FILTERS} onChange={(v) => { setFilter(v); setPage(1); }} />}
      />
      <Card className="overflow-hidden">
        {query.isError ? (
          <ErrorState message={getErrorMessage(query.error)} onRetry={() => query.refetch()} />
        ) : query.isLoading ? (
          <div className="space-y-2 p-5">{Array.from({ length: 4 }, (_, i) => <Skeleton key={i} className="h-16" />)}</div>
        ) : (
          <>
            <IncidentList incidents={query.data?.items ?? []} />
            <Pagination page={page} pageSize={PAGE_SIZE} total={query.data?.total ?? 0} onChange={setPage} />
          </>
        )}
      </Card>
    </>
  );
}
