import { Bar, BarChart, CartesianGrid, LabelList, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { ChartTooltipBox, datum, type TooltipArgs } from "@/components/charts/ChartTooltip";
import { CHART } from "@/components/charts/theme";
import { fmt } from "@/lib/utils";
import type { ServiceComparison } from "@/types/api";


/** Availability per service, sorted ascending so the worst performers stand out on top. */
export function ComparisonChart({ data }: { data: ServiceComparison[] }) {
  const rows = data
    .filter((d) => d.availability != null)
    .sort((a, b) => (a.availability ?? 0) - (b.availability ?? 0))
    .slice(0, 8);
  return (
    <ResponsiveContainer width="100%" height="100%">
      <BarChart data={rows} layout="vertical" margin={{ top: 4, right: 56, left: 8, bottom: 0 }} barCategoryGap="28%">
        <CartesianGrid stroke={CHART.grid} horizontal={false} />
        <XAxis type="number" domain={[0, 100]} tickFormatter={(v) => `${v}%`} tickLine={false} axisLine={false} tick={CHART.tick} />
        <YAxis
          type="category"
          dataKey="name"
          width={120}
          tickLine={false}
          axisLine={false}
          tick={{ fill: "#94a3b8", fontSize: 12 }}
          tickFormatter={(v: string) => (v.length > 16 ? `${v.slice(0, 15)}…` : v)}
        />
        <Tooltip
          cursor={{ fill: "rgb(255 255 255 / 0.03)" }}
          content={(args: TooltipArgs) => {
            const d = datum<ServiceComparison>(args);
            return d ? (
              <ChartTooltipBox
                title={d.is_demo ? `${d.name} · demo` : d.name}
                rows={[
                  { label: "Disponibilidade", value: fmt.percent(d.availability), color: CHART.availability },
                  { label: "Tempo médio", value: fmt.ms(d.avg_response_ms), color: CHART.latency },
                  { label: "Verificações", value: fmt.number(d.checks), color: CHART.axis },
                ]}
              />
            ) : null;
          }}
        />
        <Bar dataKey="availability" fill={CHART.availability} radius={[0, 4, 4, 0]} maxBarSize={18} minPointSize={3}>
          <LabelList
            dataKey="availability"
            position="right"
            formatter={(v: unknown) => fmt.percent(typeof v === "number" ? v : null, 1)}
            style={{ fill: "#cbd5e1", fontSize: 11 }}
          />
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  );
}
