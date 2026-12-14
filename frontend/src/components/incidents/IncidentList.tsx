import { CircleCheck, Clock, ShieldCheck } from "lucide-react";
import { Link } from "react-router";

import { IncidentStatusBadge } from "@/components/common/status";
import { EmptyState } from "@/components/common/states";
import { Button } from "@/components/ui/button";
import { useIncidentMutation } from "@/hooks/queries";
import { cn, fmt } from "@/lib/utils";
import type { Incident } from "@/types/api";

export function IncidentList({ incidents, showService = true }: { incidents: Incident[]; showService?: boolean }) {
  const mutation = useIncidentMutation();
  if (!incidents.length) {
    return <EmptyState icon={ShieldCheck} title="Nenhum incidente" description="Quando um serviço falhar repetidamente, o incidente aparece aqui com início, duração e recuperação." />;
  }
  return (
    <ul className="divide-y divide-border">
      {incidents.map((incident) => {
        const open = !incident.resolved_at;
        return (
          <li key={incident.id} className="flex flex-col gap-3 px-5 py-4 md:flex-row md:items-center">
            <div className={cn("hidden size-9 shrink-0 place-items-center rounded-lg md:grid", open ? "bg-danger/10 text-danger" : "bg-success/10 text-success")}>
              {open ? <span className="size-2.5 animate-pulse rounded-full bg-danger" /> : <CircleCheck className="size-4" />}
            </div>
            <div className="min-w-0 flex-1">
              <div className="flex flex-wrap items-center gap-2">
                <p className="font-medium">{incident.title}</p>
                <IncidentStatusBadge status={incident.status} />
              </div>
              <p className="mt-1 truncate text-xs text-muted" title={incident.cause ?? undefined}>
                {showService && (
                  <Link to={`/services/${incident.service_id}`} className="text-violet-300 hover:text-violet-200">{incident.service_name}</Link>
                )}
                {showService && " · "}
                {incident.cause ?? "Sem detalhes do erro"}
              </p>
              <p className="mt-1.5 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-subtle tabular">
                <span>Início: {fmt.dateTime(incident.started_at)}</span>
                {incident.resolved_at && <span>Recuperação: {fmt.dateTime(incident.resolved_at)}</span>}
                <span className="inline-flex items-center gap-1"><Clock className="size-3" /> {fmt.duration(incident.duration_seconds)}{open && " (em andamento)"}</span>
                <span>{incident.failed_checks} falha(s)</span>
              </p>
            </div>
            {open && (
              <div className="flex shrink-0 gap-2">
                {incident.status === "investigating" && (
                  <Button size="sm" variant="secondary" loading={mutation.isPending && mutation.variables?.id === incident.id && mutation.variables.status === "identified"}
                    onClick={() => mutation.mutate({ id: incident.id, status: "identified" })}>
                    Marcar identificado
                  </Button>
                )}
                <Button size="sm" variant="outline" loading={mutation.isPending && mutation.variables?.id === incident.id && mutation.variables.status === "resolved"}
                  onClick={() => mutation.mutate({ id: incident.id, status: "resolved" })}>
                  Resolver
                </Button>
              </div>
            )}
          </li>
        );
      })}
    </ul>
  );
}
