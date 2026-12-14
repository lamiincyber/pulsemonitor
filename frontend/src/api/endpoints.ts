import { http } from "@/lib/api";
import type {
  Check,
  CheckResult,
  DashboardSummary,
  Incident,
  IncidentStatus,
  Notification,
  Page,
  Period,
  PublicStatusPage,
  Service,
  ServiceMetrics,
  ServicePayload,
  ServiceStatus,
  TokenResponse,
  User,
} from "@/types/api";

const data = <T,>(promise: Promise<{ data: T }>) => promise.then((r) => r.data);

export const authApi = {
  login: (body: { email: string; password: string }) => data<TokenResponse>(http.post("/auth/login", body)),
  register: (body: { email: string; full_name: string; password: string }) =>
    data<TokenResponse>(http.post("/auth/register", body)),
  me: () => data<User>(http.get("/auth/me")),
  forgotPassword: (email: string) => data<{ message: string }>(http.post("/auth/forgot-password", { email })),
  resetPassword: (token: string, new_password: string) =>
    data<{ message: string }>(http.post("/auth/reset-password", { token, new_password })),
};

export const accountApi = {
  updateProfile: (full_name: string) => data<User>(http.patch("/account/profile", { full_name })),
  changePassword: (body: { current_password: string; new_password: string }) =>
    data<TokenResponse>(http.post("/account/password", body)),
  updatePreferences: (body: Pick<User, "failure_threshold" | "default_interval_seconds" | "default_timeout_seconds" | "notify_on_recovery">) =>
    data<User>(http.put("/account/preferences", body)),
  updateStatusPage: (body: { status_page_slug: string | null; status_page_title: string | null }) =>
    data<User>(http.put("/account/status-page", body)),
};

export interface ServiceListParams {
  page?: number;
  page_size?: number;
  search?: string;
  status?: ServiceStatus;
}

export const servicesApi = {
  list: (params: ServiceListParams) => data<Page<Service>>(http.get("/services", { params })),
  get: (id: string) => data<Service>(http.get(`/services/${id}`)),
  create: (body: ServicePayload) => data<Service>(http.post("/services", body)),
  update: (id: string, body: ServicePayload) => data<Service>(http.put(`/services/${id}`, body)),
  remove: (id: string) => http.delete(`/services/${id}`),
  pause: (id: string) => data<Service>(http.post(`/services/${id}/pause`)),
  resume: (id: string) => data<Service>(http.post(`/services/${id}/resume`)),
  check: (id: string) => data<Check>(http.post(`/services/${id}/check`)),
  checks: (id: string, params: { page: number; page_size: number; period?: Period; result?: CheckResult }) =>
    data<Page<Check>>(http.get(`/services/${id}/checks`, { params })),
  metrics: (id: string, period: Period) => data<ServiceMetrics>(http.get(`/services/${id}/metrics`, { params: { period } })),
};

export const dashboardApi = {
  summary: (period: Period) => data<DashboardSummary>(http.get("/dashboard/summary", { params: { period } })),
};

export const incidentsApi = {
  list: (params: { page: number; page_size: number; status?: IncidentStatus; service_id?: string; only_open?: boolean }) =>
    data<Page<Incident>>(http.get("/incidents", { params })),
  get: (id: string) => data<Incident>(http.get(`/incidents/${id}`)),
  update: (id: string, status: "identified" | "resolved") => data<Incident>(http.patch(`/incidents/${id}`, { status })),
};

export const notificationsApi = {
  list: (params: { page: number; page_size: number; unread_only?: boolean }) =>
    data<Page<Notification>>(http.get("/notifications", { params })),
  unreadCount: () => data<{ unread: number }>(http.get("/notifications/unread-count")),
  markRead: (id: string) => data<Notification>(http.patch(`/notifications/${id}/read`)),
  markAllRead: () => data<{ message: string }>(http.post("/notifications/read-all")),
};

export const publicApi = {
  status: (slug: string) => data<PublicStatusPage>(http.get(`/public/status/${slug}`)),
};
