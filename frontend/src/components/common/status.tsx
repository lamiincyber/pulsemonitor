import { CircleCheck, CircleDashed, CircleDot, CirclePause, CircleX, TriangleAlert } from "lucide-react";

import { Badge, type BadgeTone } from "@/components/ui/badge";
import { cn } from "@/lib/utils";
import type { CheckResult, IncidentStatus, ServiceStatus } from "@/types/api";

export const SERVICE_STATUS: Record<ServiceStatus, { label: string; tone: BadgeTone; dot: string; icon: typeof CircleCheck }> = {
  up: { label: "Online", tone: "success", dot: "bg-success", icon: CircleCheck },
  degraded: { label: "Instável", tone: "warning", dot: "bg-warning", icon: TriangleAlert },
  down: { label: "Offline", tone: "danger", dot: "bg-danger", icon: CircleX },
  paused: { label: "Pausado", tone: "neutral", dot: "bg-subtle", icon: CirclePause },
  pending: { label: "Aguardando", tone: "info", dot: "bg-accent", icon: CircleDashed },
};

export function StatusDot({ status, className }: { status: ServiceStatus; className?: string }) {
  const meta = SERVICE_STATUS[status];
  const animated = status === "up" || status === "down";
  return (
    <span className={cn("relative inline-flex size-2.5 shrink-0", className)} aria-hidden>
      {animated && <span className={cn("absolute inset-0 rounded-full animate-pulse-ring", meta.dot)} />}
      <span className={cn("relative inline-flex size-2.5 rounded-full", meta.dot)} />
    </span>
  );
}

export function ServiceStatusBadge({ status }: { status: ServiceStatus }) {
  const meta = SERVICE_STATUS[status];
  return (
    <Badge tone={meta.tone}>
      <StatusDot status={status} className="size-1.5 [&>span]:size-1.5" />
      {meta.label}
    </Badge>
  );
}

export const CHECK_RESULT: Record<CheckResult, { label: string; tone: BadgeTone }> = {
  success: { label: "Sucesso", tone: "success" },
  failure: { label: "Falha HTTP", tone: "danger" },
  timeout: { label: "Timeout", tone: "warning" },
  connection_error: { label: "Erro de conexão", tone: "danger" },
  blocked: { label: "Bloqueado (SSRF)", tone: "neutral" },
  internal_error: { label: "Erro do monitor", tone: "neutral" },
};

export function CheckResultBadge({ result }: { result: CheckResult }) {
  const meta = CHECK_RESULT[result];
  return <Badge tone={meta.tone}>{meta.label}</Badge>;
}

export const INCIDENT_STATUS: Record<IncidentStatus, { label: string; tone: BadgeTone }> = {
  investigating: { label: "Investigando", tone: "danger" },
  identified: { label: "Identificado", tone: "warning" },
  resolved: { label: "Resolvido", tone: "success" },
};

export function IncidentStatusBadge({ status }: { status: IncidentStatus }) {
  const meta = INCIDENT_STATUS[status];
  return (
    <Badge tone={meta.tone}>
      {status === "resolved" ? <CircleCheck /> : <CircleDot />}
      {meta.label}
    </Badge>
  );
}
