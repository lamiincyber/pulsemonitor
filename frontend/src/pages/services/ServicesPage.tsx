import { Plus, Search, Server, SearchX } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router";

import { PageHeader } from "@/components/common/PageHeader";
import { Pagination } from "@/components/common/Pagination";
import { SegmentedControl } from "@/components/common/SegmentedControl";
import { EmptyState, ErrorState } from "@/components/common/states";
import { ServicesTable } from "@/components/services/ServicesTable";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { useServices } from "@/hooks/queries";
import { useDebounced } from "@/hooks/useDebounced";
import { getErrorMessage } from "@/lib/api";
import type { ServiceStatus } from "@/types/api";

type Filter = "all" | ServiceStatus;
const FILTERS: { value: Filter; label: string }[] = [
  { value: "all", label: "Todos" },
  { value: "up", label: "Online" },
  { value: "degraded", label: "Instáveis" },
  { value: "down", label: "Offline" },
  { value: "paused", label: "Pausados" },
];
const PAGE_SIZE = 10;

export function ServicesPage() {
  const [search, setSearch] = useState("");
  const [filter, setFilter] = useState<Filter>("all");
  const [page, setPage] = useState(1);
  const debouncedSearch = useDebounced(search.trim());
  const query = useServices({
    page,
    page_size: PAGE_SIZE,
    search: debouncedSearch || undefined,
    status: filter === "all" ? undefined : filter,
  });
  const filtered = Boolean(debouncedSearch) || filter !== "all";

  return (
    <>
      <PageHeader
        title="Meus serviços"
        description="Gerencie as APIs e sites monitorados pela sua conta."
        actions={
          <Button asChild>
            <Link to="/services/new"><Plus /> Novo serviço</Link>
          </Button>
        }
      />

      <Card>
        <div className="flex flex-col gap-3 border-b border-border p-4 md:flex-row md:items-center md:justify-between">
          <div className="relative w-full md:max-w-xs">
            <Search className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-subtle" />
            <Input
              placeholder="Buscar por nome ou URL…"
              className="pl-9"
              value={search}
              onChange={(e) => { setSearch(e.target.value); setPage(1); }}
              aria-label="Buscar serviços"
            />
          </div>
          <div className="overflow-x-auto">
            <SegmentedControl ariaLabel="Filtrar por status" value={filter} options={FILTERS} onChange={(v) => { setFilter(v); setPage(1); }} />
          </div>
        </div>

        {query.isError ? (
          <ErrorState message={getErrorMessage(query.error)} onRetry={() => query.refetch()} />
        ) : query.isLoading ? (
          <div className="space-y-2 p-5">{Array.from({ length: 5 }, (_, i) => <Skeleton key={i} className="h-14" />)}</div>
        ) : query.data?.items.length ? (
          <>
            <ServicesTable services={query.data.items} />
            <Pagination page={page} pageSize={PAGE_SIZE} total={query.data.total} onChange={setPage} />
          </>
        ) : filtered ? (
          <EmptyState icon={SearchX} title="Nenhum serviço encontrado" description="Ajuste a busca ou o filtro de status." />
        ) : (
          <EmptyState
            icon={Server}
            title="Cadastre seu primeiro serviço"
            description="Informe a URL de uma API ou site e o PulseMonitor começa a verificá-la automaticamente."
            action={<Button asChild><Link to="/services/new"><Plus /> Novo serviço</Link></Button>}
          />
        )}
      </Card>
    </>
  );
}
