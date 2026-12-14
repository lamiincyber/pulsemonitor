import { Tooltip } from "@/components/ui/tooltip";
import { cn, fmt } from "@/lib/utils";

interface UptimeBarsProps {
  days: { day: string; availability: number | null }[];
  className?: string;
}

function tone(availability: number | null) {
  if (availability == null) return "bg-border";
  if (availability >= 99) return "bg-success";
  if (availability >= 95) return "bg-warning";
  return "bg-danger";
}

/** One bar per day; color + tooltip with the exact value (never color alone). */
export function UptimeBars({ days, className }: UptimeBarsProps) {
  return (
    <div className={cn("flex h-8 items-stretch gap-[2px]", className)} role="list" aria-label="Disponibilidade diária">
      {days.map((day) => (
        <Tooltip
          key={day.day}
          content={
            <span>
              {new Date(`${day.day}T12:00:00`).toLocaleDateString("pt-BR", { day: "2-digit", month: "short" })} ·{" "}
              {day.availability == null ? "sem dados" : fmt.percent(day.availability)}
            </span>
          }
        >
          <div role="listitem" className={cn("flex-1 rounded-[3px] transition-opacity hover:opacity-70", tone(day.availability))} />
        </Tooltip>
      ))}
    </div>
  );
}
