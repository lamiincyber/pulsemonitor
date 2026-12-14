import { Bell, CircleCheck, CircleX } from "lucide-react";
import { Link, useNavigate } from "react-router";

import { DropdownMenu, DropdownMenuContent, DropdownMenuTrigger } from "@/components/ui/dropdown-menu";
import { useNotificationMutations, useNotifications, useUnreadCount } from "@/hooks/queries";
import { cn, fmt } from "@/lib/utils";

export function NotificationBell() {
  const navigate = useNavigate();
  const { data: count } = useUnreadCount();
  const { data } = useNotifications({ page: 1, page_size: 6 });
  const { markRead, markAllRead } = useNotificationMutations();
  const unread = count?.unread ?? 0;

  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <button
          className="relative grid size-9 cursor-pointer place-items-center rounded-lg border border-border bg-card text-muted transition hover:border-border-strong hover:text-foreground"
          aria-label={`Notificações${unread ? ` (${unread} não lidas)` : ""}`}
        >
          <Bell className="size-4" />
          {unread > 0 && (
            <span className="absolute -right-1 -top-1 grid min-w-4 place-items-center rounded-full bg-danger px-1 text-[10px] font-semibold text-white ring-2 ring-background tabular">
              {unread > 9 ? "9+" : unread}
            </span>
          )}
        </button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="w-[22rem] p-0">
        <div className="flex items-center justify-between border-b border-border px-4 py-3">
          <span className="text-sm font-semibold">Notificações</span>
          {unread > 0 && (
            <button onClick={() => markAllRead.mutate()} className="cursor-pointer text-xs text-violet-300 hover:text-violet-200">
              Marcar todas como lidas
            </button>
          )}
        </div>
        <div className="max-h-96 overflow-y-auto">
          {data?.items.length ? (
            data.items.map((n) => {
              const down = n.type === "service_down";
              const Icon = down ? CircleX : CircleCheck;
              return (
                <button
                  key={n.id}
                  onClick={() => {
                    if (!n.read_at) markRead.mutate(n.id);
                    if (n.service_id) navigate(`/services/${n.service_id}`);
                  }}
                  className={cn(
                    "flex w-full cursor-pointer gap-3 border-b border-border/60 px-4 py-3 text-left transition hover:bg-white/[0.03]",
                    !n.read_at && "bg-primary/[0.04]",
                  )}
                >
                  <Icon className={cn("mt-0.5 size-4 shrink-0", down ? "text-danger" : "text-success")} />
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-sm font-medium">{n.title}</p>
                    <p className="line-clamp-2 text-xs text-muted">{n.message}</p>
                    <p className="mt-1 text-[11px] text-subtle">{fmt.relative(n.created_at)}</p>
                  </div>
                  {!n.read_at && <span className="mt-1.5 size-2 shrink-0 rounded-full bg-primary" aria-label="Não lida" />}
                </button>
              );
            })
          ) : (
            <p className="px-4 py-8 text-center text-sm text-muted">Nenhuma notificação por enquanto.</p>
          )}
        </div>
        <Link to="/notifications" className="block px-4 py-2.5 text-center text-xs font-medium text-muted hover:text-foreground">
          Ver todas
        </Link>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
