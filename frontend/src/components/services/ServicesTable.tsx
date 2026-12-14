import { useNavigate } from "react-router";

import { DemoBadge } from "@/components/common/DemoBadge";
import { ServiceStatusBadge } from "@/components/common/status";
import { ServiceActionsMenu } from "@/components/services/ServiceActions";
import { cn, fmt } from "@/lib/utils";
import type { Service } from "@/types/api";

function uptimeColor(value: number | null) {
  if (value == null) return "text-subtle";
  if (value >= 99) return "text-success";
  if (value >= 95) return "text-warning";
  return "text-danger";
}

export function ServicesTable({ services, compact = false }: { services: Service[]; compact?: boolean }) {
  const navigate = useNavigate();
  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[720px] text-sm">
        <thead>
          <tr className="border-b border-border text-left text-[11px] font-medium uppercase tracking-wider text-subtle">
            <th className="px-5 py-3 font-medium">Serviço</th>
            <th className="px-3 py-3 font-medium">Status</th>
            <th className="px-3 py-3 text-right font-medium">Resposta</th>
            <th className="px-3 py-3 text-right font-medium">Uptime 24h</th>
            <th className="px-3 py-3 font-medium">Última verificação</th>
            {!compact && <th className="px-3 py-3 font-medium">Intervalo</th>}
            <th className="w-12 px-3 py-3" />
          </tr>
        </thead>
        <tbody>
          {services.map((service) => (
            <tr
              key={service.id}
              onClick={() => navigate(`/services/${service.id}`)}
              className="group cursor-pointer border-b border-border/60 transition-colors last:border-0 hover:bg-white/[0.02]"
            >
              <td className="max-w-[320px] px-5 py-3.5">
                <p className="flex items-center gap-2 font-medium group-hover:text-violet-200">
                  <span className="truncate">{service.name}</span>
                  {service.is_demo && <DemoBadge />}
                </p>
                <p className="truncate font-mono text-xs text-subtle">
                  <span className="mr-1.5 text-muted">{service.http_method}</span>
                  {service.url}
                </p>
              </td>
              <td className="px-3 py-3.5"><ServiceStatusBadge status={service.status} /></td>
              <td className="px-3 py-3.5 text-right tabular">
                <span className={cn(service.last_response_time_ms && service.last_response_time_ms > 1000 && "text-warning")}>
                  {fmt.ms(service.last_response_time_ms)}
                </span>
                {service.last_status_code && <p className="text-xs text-subtle">HTTP {service.last_status_code}</p>}
              </td>
              <td className={cn("px-3 py-3.5 text-right font-medium tabular", uptimeColor(service.uptime_24h))}>
                {fmt.percent(service.uptime_24h)}
              </td>
              <td className="px-3 py-3.5 text-muted" title={fmt.dateTime(service.last_checked_at)}>
                {fmt.relative(service.last_checked_at)}
              </td>
              {!compact && <td className="px-3 py-3.5 text-muted tabular">{fmt.interval(service.interval_seconds)}</td>}
              <td className="px-3 py-3.5 text-right"><ServiceActionsMenu service={service} /></td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
