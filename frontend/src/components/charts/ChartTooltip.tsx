interface Row {
  label: string;
  value: string;
  color: string;
}

export function ChartTooltipBox({ title, rows }: { title: string; rows: Row[] }) {
  return (
    <div className="min-w-40 rounded-lg border border-border-strong bg-elevated/95 px-3 py-2.5 shadow-2xl backdrop-blur">
      <p className="mb-1.5 text-[11px] font-medium text-muted">{title}</p>
      {rows.map((row) => (
        <div key={row.label} className="flex items-center justify-between gap-4 text-xs">
          <span className="flex items-center gap-1.5 text-muted">
            <span className="size-2 rounded-sm" style={{ background: row.color }} />
            {row.label}
          </span>
          <span className="font-medium text-foreground tabular">{row.value}</span>
        </div>
      ))}
    </div>
  );
}

export interface TooltipArgs {
  active?: boolean;
  payload?: readonly { payload?: unknown }[];
}

/** Extracts the hovered datum from Recharts' tooltip props. */
export function datum<T>({ active, payload }: TooltipArgs): T | null {
  const first = payload?.[0]?.payload;
  return active && first ? (first as T) : null;
}
