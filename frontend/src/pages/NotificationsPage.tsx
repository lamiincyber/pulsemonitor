import { BellOff, CheckCheck, CircleCheck, CircleX } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router";

import { PageHeader } from "@/components/common/PageHeader";
import { Pagination } from "@/components/common/Pagination";
import { SegmentedControl } from "@/components/common/SegmentedControl";
import { EmptyState, ErrorState } from "@/components/common/states";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { useNotificationMutations, useNotifications, useUnreadCount } from "@/hooks/queries";
import { getErrorMessage } from "@/lib/api";
import { cn, fmt } from "@/lib/utils";

const PAGE_SIZE = 20;

export function NotificationsPage() {
  const [filter, setFilter] = useState<"all" | "unread">("all");
  const [page, setPage] = useState(1);
  const query = useNotifications({ page, page_size: PAGE_SIZE, unread_only: filter === "unread" || undefined });
  const unread = useUnreadCount().data?.unread ?? 0;
  const { markRead, markAllRead } = useNotificationMutations();

  return (
    <>
      <PageHeader
        title="Notificações"
        description="Alertas gerados quando serviços caem ou se recuperam."
        actions={
          <>
            <SegmentedControl ariaLabel="Filtrar notificações" value={filter} onChange={(v) => { setFilter(v); setPage(1); }}
              options={[{ value: "all", label: "Todas" }, { value: "unread", label: `Não lidas (${unread})` }]} />
            <Button variant="secondary" disabled={!unread} loading={markAllRead.isPending} onClick={() => markAllRead.mutate()}>
              <CheckCheck /> Marcar todas como lidas
            </Button>
          </>
        }
      />
      <Card className="overflow-hidden">
        {query.isError ? (
          <ErrorState message={getErrorMessage(query.error)} onRetry={() => query.refetch()} />
        ) : query.isLoading ? (
          <div className="space-y-2 p-5">{Array.from({ length: 5 }, (_, i) => <Skeleton key={i} className="h-14" />)}</div>
        ) : !query.data?.items.length ? (
          <EmptyState icon={BellOff} title="Tudo tranquilo" description={filter === "unread" ? "Você não tem notificações não lidas." : "Nenhum alerta foi gerado até agora."} />
        ) : (
          <>
            <ul className="divide-y divide-border">
              {query.data.items.map((n) => {
                const down = n.type === "service_down";
                const Icon = down ? CircleX : CircleCheck;
                return (
                  <li key={n.id} className={cn("flex items-start gap-4 px-5 py-4", !n.read_at && "bg-primary/[0.04]")}>
                    <span className={cn("grid size-9 shrink-0 place-items-center rounded-lg", down ? "bg-danger/10 text-danger" : "bg-success/10 text-success")}>
                      <Icon className="size-4" />
                    </span>
                    <div className="min-w-0 flex-1">
                      <p className="font-medium">{n.title}</p>
                      <p className="mt-0.5 text-sm text-muted">{n.message}</p>
                      <p className="mt-1.5 text-xs text-subtle">
                        {fmt.dateTime(n.created_at)} · {fmt.relative(n.created_at)}
                        {n.service_id && (
                          <> · <Link to={`/services/${n.service_id}`} className="text-violet-300 hover:text-violet-200">ver serviço</Link></>
                        )}
                      </p>
                    </div>
                    {n.read_at ? (
                      <span className="shrink-0 text-xs text-subtle">Lida</span>
                    ) : (
                      <Button size="sm" variant="ghost" onClick={() => markRead.mutate(n.id)}>Marcar como lida</Button>
                    )}
                  </li>
                );
              })}
            </ul>
            <Pagination page={page} pageSize={PAGE_SIZE} total={query.data.total} onChange={setPage} />
          </>
        )}
      </Card>
    </>
  );
}
