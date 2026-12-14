import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";

import {
  dashboardApi,
  incidentsApi,
  notificationsApi,
  publicApi,
  servicesApi,
  type ServiceListParams,
} from "@/api/endpoints";
import { getErrorMessage } from "@/lib/api";
import type { CheckResult, IncidentStatus, Period, ServicePayload } from "@/types/api";

const LIVE = 15_000;

export const keys = {
  dashboard: (period: Period) => ["dashboard", period] as const,
  services: (params?: ServiceListParams) => ["services", params ?? {}] as const,
  service: (id: string) => ["service", id] as const,
  metrics: (id: string, period: Period) => ["service", id, "metrics", period] as const,
  checks: (id: string, params: object) => ["service", id, "checks", params] as const,
  incidents: (params: object) => ["incidents", params] as const,
  notifications: (params: object) => ["notifications", params] as const,
  unread: ["notifications", "unread"] as const,
};

export function useDashboard(period: Period) {
  return useQuery({ queryKey: keys.dashboard(period), queryFn: () => dashboardApi.summary(period), refetchInterval: LIVE });
}

export function useServices(params: ServiceListParams) {
  return useQuery({
    queryKey: keys.services(params),
    queryFn: () => servicesApi.list(params),
    placeholderData: keepPreviousData,
    refetchInterval: LIVE,
  });
}

export function useService(id: string) {
  return useQuery({ queryKey: keys.service(id), queryFn: () => servicesApi.get(id), refetchInterval: LIVE });
}

export function useServiceMetrics(id: string, period: Period) {
  return useQuery({
    queryKey: keys.metrics(id, period),
    queryFn: () => servicesApi.metrics(id, period),
    placeholderData: keepPreviousData,
    refetchInterval: LIVE,
  });
}

export function useChecks(id: string, params: { page: number; page_size: number; period?: Period; result?: CheckResult }) {
  return useQuery({
    queryKey: keys.checks(id, params),
    queryFn: () => servicesApi.checks(id, params),
    placeholderData: keepPreviousData,
    refetchInterval: LIVE,
  });
}

export function useIncidents(params: { page: number; page_size: number; status?: IncidentStatus; service_id?: string; only_open?: boolean }) {
  return useQuery({
    queryKey: keys.incidents(params),
    queryFn: () => incidentsApi.list(params),
    placeholderData: keepPreviousData,
    refetchInterval: LIVE,
  });
}

export function useNotifications(params: { page: number; page_size: number; unread_only?: boolean }) {
  return useQuery({
    queryKey: keys.notifications(params),
    queryFn: () => notificationsApi.list(params),
    placeholderData: keepPreviousData,
    refetchInterval: LIVE,
  });
}

export function useUnreadCount() {
  return useQuery({ queryKey: keys.unread, queryFn: notificationsApi.unreadCount, refetchInterval: LIVE });
}

export function usePublicStatus(slug: string) {
  return useQuery({ queryKey: ["public", slug], queryFn: () => publicApi.status(slug), refetchInterval: 30_000, retry: false });
}

/** Invalidates everything derived from services after a mutation. */
function useInvalidateMonitoring() {
  const client = useQueryClient();
  return () =>
    Promise.all(
      ["services", "service", "dashboard", "incidents", "notifications"].map((key) =>
        client.invalidateQueries({ queryKey: [key] }),
      ),
    );
}

export function useServiceMutations() {
  const invalidate = useInvalidateMonitoring();
  const onError = (error: unknown) => toast.error(getErrorMessage(error));

  return {
    create: useMutation({
      mutationFn: (body: ServicePayload) => servicesApi.create(body),
      onSuccess: () => { toast.success("Serviço cadastrado. A primeira verificação começa em instantes."); return invalidate(); },
    }),
    update: useMutation({
      mutationFn: ({ id, body }: { id: string; body: ServicePayload }) => servicesApi.update(id, body),
      onSuccess: () => { toast.success("Serviço atualizado."); return invalidate(); },
    }),
    remove: useMutation({
      mutationFn: (id: string) => servicesApi.remove(id),
      onSuccess: () => { toast.success("Serviço excluído."); return invalidate(); },
      onError,
    }),
    pause: useMutation({
      mutationFn: (id: string) => servicesApi.pause(id),
      onSuccess: () => { toast.success("Monitoramento pausado."); return invalidate(); },
      onError,
    }),
    resume: useMutation({
      mutationFn: (id: string) => servicesApi.resume(id),
      onSuccess: () => { toast.success("Monitoramento retomado."); return invalidate(); },
      onError,
    }),
    check: useMutation({
      mutationFn: (id: string) => servicesApi.check(id),
      onSuccess: (check) => {
        if (check.result === "success") toast.success(`Online — HTTP ${check.status_code} em ${check.response_time_ms} ms`);
        else toast.error(check.error_message ?? "Verificação falhou.");
        return invalidate();
      },
      onError,
    }),
  };
}

export function useIncidentMutation() {
  const invalidate = useInvalidateMonitoring();
  return useMutation({
    mutationFn: ({ id, status }: { id: string; status: "identified" | "resolved" }) => incidentsApi.update(id, status),
    onSuccess: (incident) => {
      toast.success(incident.status === "resolved" ? "Incidente resolvido." : "Incidente marcado como identificado.");
      return invalidate();
    },
    onError: (error) => toast.error(getErrorMessage(error)),
  });
}

export function useNotificationMutations() {
  const client = useQueryClient();
  const invalidate = () => client.invalidateQueries({ queryKey: ["notifications"] });
  return {
    markRead: useMutation({ mutationFn: notificationsApi.markRead, onSuccess: invalidate }),
    markAllRead: useMutation({
      mutationFn: notificationsApi.markAllRead,
      onSuccess: () => { toast.success("Todas as notificações foram marcadas como lidas."); return invalidate(); },
    }),
  };
}
