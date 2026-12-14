export type ServiceStatus = "pending" | "up" | "degraded" | "down" | "paused";
export type HttpMethod = "GET" | "HEAD" | "OPTIONS";
export type CheckResult = "success" | "failure" | "timeout" | "connection_error" | "blocked" | "internal_error";
export type IncidentStatus = "investigating" | "identified" | "resolved";
export type NotificationType = "service_down" | "service_recovered";
export type Period = "1h" | "24h" | "7d" | "30d";

export interface Page<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}

export interface User {
  id: string;
  email: string;
  full_name: string;
  created_at: string;
  failure_threshold: number;
  default_interval_seconds: number;
  default_timeout_seconds: number;
  notify_on_recovery: boolean;
  status_page_slug: string | null;
  status_page_title: string | null;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
  user: User;
}

export interface Service {
  id: string;
  name: string;
  url: string;
  description: string | null;
  http_method: HttpMethod;
  expected_status_code: number | null;
  interval_seconds: number;
  timeout_seconds: number;
  is_active: boolean;
  is_public: boolean;
  /** Demonstration data created by the seed script (read-only, never probed). */
  is_demo: boolean;
  status: ServiceStatus;
  consecutive_failures: number;
  last_checked_at: string | null;
  last_status_code: number | null;
  last_response_time_ms: number | null;
  next_check_at: string | null;
  created_at: string;
  updated_at: string;
  uptime_24h: number | null;
}

export interface ServicePayload {
  name: string;
  url: string;
  description: string | null;
  http_method: HttpMethod;
  expected_status_code: number | null;
  interval_seconds: number;
  timeout_seconds: number;
  is_active: boolean;
  is_public: boolean;
}

export interface Check {
  id: number;
  service_id: string;
  checked_at: string;
  result: CheckResult;
  status_code: number | null;
  response_time_ms: number | null;
  error_message: string | null;
  is_manual: boolean;
}

export interface SeriesPoint {
  bucket: string;
  checks: number;
  failures: number;
  availability: number | null;
  avg_response_ms: number | null;
}

export interface ServiceMetrics {
  service_id: string;
  period: Period;
  availability: number | null;
  avg_response_ms: number | null;
  min_response_ms: number | null;
  max_response_ms: number | null;
  p95_response_ms: number | null;
  total_checks: number;
  successful_checks: number;
  failed_checks: number;
  excluded_checks: number;
  incidents: number;
  series: SeriesPoint[];
}

export interface ServiceComparison {
  service_id: string;
  name: string;
  is_demo: boolean;
  availability: number | null;
  avg_response_ms: number | null;
  checks: number;
}

export interface DashboardSummary {
  period: Period;
  total_services: number;
  online: number;
  offline: number;
  degraded: number;
  paused: number;
  pending: number;
  avg_availability: number | null;
  avg_response_ms: number | null;
  active_incidents: number;
  unread_notifications: number;
  series: SeriesPoint[];
  comparison: ServiceComparison[];
}

export interface Incident {
  id: string;
  service_id: string;
  service_name: string;
  status: IncidentStatus;
  title: string;
  cause: string | null;
  started_at: string;
  resolved_at: string | null;
  duration_seconds: number;
  failed_checks: number;
}

export interface Notification {
  id: string;
  type: NotificationType;
  title: string;
  message: string;
  service_id: string | null;
  incident_id: string | null;
  read_at: string | null;
  created_at: string;
}

export interface PublicService {
  name: string;
  description: string | null;
  status: ServiceStatus;
  uptime_30d: number | null;
  last_checked_at: string | null;
  history: { day: string; availability: number | null }[];
}

export interface PublicIncident {
  service_name: string;
  title: string;
  status: IncidentStatus;
  started_at: string;
  resolved_at: string | null;
}

export interface PublicStatusPage {
  title: string;
  overall_status: "operational" | "degraded" | "outage" | "unknown";
  generated_at: string;
  services: PublicService[];
  active_incidents: PublicIncident[];
  recent_incidents: PublicIncident[];
}

export const PERIOD_BUCKET_SECONDS: Record<Period, number> = {
  "1h": 300,
  "24h": 3600,
  "7d": 21600,
  "30d": 86400,
};
