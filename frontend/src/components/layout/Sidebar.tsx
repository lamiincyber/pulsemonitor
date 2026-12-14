import {
  ChartColumn,
  Globe,
  LayoutDashboard,
  LogOut,
  Radar,
  Server,
  Settings,
  TriangleAlert,
  type LucideIcon,
} from "lucide-react";
import { NavLink } from "react-router";

import { Logo } from "@/components/common/Logo";
import { Tooltip } from "@/components/ui/tooltip";
import { useDashboard } from "@/hooks/queries";
import { cn } from "@/lib/utils";
import { useAuth } from "@/providers/AuthProvider";

interface NavItem {
  to: string;
  label: string;
  icon: LucideIcon;
  end?: boolean;
}

const NAV: NavItem[] = [
  { to: "/", label: "Dashboard", icon: LayoutDashboard, end: true },
  { to: "/services", label: "Meus serviços", icon: Server },
  { to: "/monitoring", label: "Monitoramento", icon: Radar },
  { to: "/incidents", label: "Incidentes", icon: TriangleAlert },
  { to: "/reports", label: "Relatórios", icon: ChartColumn },
  { to: "/status-page", label: "Status Page", icon: Globe },
  { to: "/settings", label: "Configurações", icon: Settings },
];

function initials(name: string) {
  return name.split(" ").filter(Boolean).slice(0, 2).map((p) => p[0]?.toUpperCase()).join("");
}

export function Sidebar({ onNavigate }: { onNavigate?: () => void }) {
  const { user, signOut } = useAuth();
  const { data: summary } = useDashboard("24h");

  return (
    <div className="flex h-full flex-col bg-sidebar">
      <div className="px-5 pb-6 pt-5">
        <Logo />
      </div>

      <div className="px-3">
        <p className="px-3 pb-2 text-[10px] font-semibold uppercase tracking-[0.16em] text-subtle">Menu</p>
        <nav className="space-y-0.5" aria-label="Navegação principal">
          {NAV.map(({ to, label, icon: Icon, end }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              onClick={onNavigate}
              className={({ isActive }) =>
                cn(
                  "group relative flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-all",
                  isActive ? "bg-primary/12 text-foreground" : "text-muted hover:bg-white/[0.04] hover:text-foreground",
                )
              }
            >
              {({ isActive }) => (
                <>
                  {isActive && <span className="absolute -left-3 top-1/2 h-5 w-[3px] -translate-y-1/2 rounded-r-full bg-primary" />}
                  <Icon className={cn("size-[18px] transition-colors", isActive ? "text-violet-300" : "text-subtle group-hover:text-muted")} />
                  <span className="flex-1">{label}</span>
                  {to === "/incidents" && summary && summary.active_incidents > 0 && (
                    <span className="rounded-full bg-danger/15 px-1.5 py-0.5 text-[10px] font-semibold text-danger tabular">
                      {summary.active_incidents}
                    </span>
                  )}
                </>
              )}
            </NavLink>
          ))}
        </nav>
      </div>

      {summary && summary.total_services > 0 && (
        <div className="mx-4 mt-6 rounded-xl border border-border bg-card/60 p-3.5">
          <p className="text-[11px] font-medium text-muted">Saúde da frota (24h)</p>
          <div className="mt-2 flex items-baseline gap-1.5">
            <span className="text-lg font-semibold tabular">
              {summary.online}/{summary.total_services - summary.paused}
            </span>
            <span className="text-xs text-subtle">online</span>
          </div>
          <div className="mt-2.5 flex h-1.5 gap-[2px] overflow-hidden rounded-full">
            {[
              [summary.online, "bg-success"],
              [summary.degraded, "bg-warning"],
              [summary.offline, "bg-danger"],
              [summary.pending + summary.paused, "bg-border-strong"],
            ]
              .filter(([count]) => Number(count) > 0)
              .map(([count, color]) => (
                <span key={String(color)} className={cn("h-full rounded-full", String(color))} style={{ flexGrow: Number(count) }} />
              ))}
          </div>
        </div>
      )}

      <div className="mt-auto border-t border-border p-3">
        <div className="flex items-center gap-3 rounded-lg px-2 py-2">
          <div className="grid size-9 shrink-0 place-items-center rounded-full bg-gradient-to-br from-violet-500/30 to-indigo-500/20 text-xs font-semibold text-violet-200 ring-1 ring-primary/30">
            {user ? initials(user.full_name) : "?"}
          </div>
          <div className="min-w-0 flex-1">
            <p className="truncate text-sm font-medium">{user?.full_name}</p>
            <p className="truncate text-xs text-subtle">{user?.email}</p>
          </div>
          <Tooltip content="Sair">
            <button
              onClick={signOut}
              className="cursor-pointer rounded-md p-2 text-subtle transition hover:bg-danger/10 hover:text-danger"
              aria-label="Sair da conta"
            >
              <LogOut className="size-4" />
            </button>
          </Tooltip>
        </div>
      </div>
    </div>
  );
}
