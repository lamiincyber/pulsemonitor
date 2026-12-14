import { Area, AreaChart, Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { ChartTooltipBox, datum, type TooltipArgs } from "@/components/charts/ChartTooltip";
import { CHART } from "@/components/charts/theme";
import { fmt } from "@/lib/utils";
import type { SeriesPoint } from "@/types/api";

interface SeriesChartProps {
  data: SeriesPoint[];
  bucketSeconds: number;
}


const axisProps = { tickLine: false, axisLine: false, tick: CHART.tick } as const;

function GradientDef({ id, color }: { id: string; color: string }) {
  return (
    <defs>
      <linearGradient id={id} x1="0" y1="0" x2="0" y2="1">
        <stop offset="0%" stopColor={color} stopOpacity={0.35} />
        <stop offset="100%" stopColor={color} stopOpacity={0} />
      </linearGradient>
    </defs>
  );
}

export function AvailabilityChart({ data, bucketSeconds }: SeriesChartProps) {
  const values = data.map((d) => d.availability).filter((v): v is number => v != null);
  const floor = values.length ? Math.max(0, Math.floor(Math.min(...values) - 2)) : 0;
  return (
    <ResponsiveContainer width="100%" height="100%">
      <AreaChart data={data} margin={{ top: 8, right: 16, left: 0, bottom: 0 }}>
        <GradientDef id="availability" color={CHART.availability} />
        <CartesianGrid stroke={CHART.grid} vertical={false} />
        <XAxis dataKey="bucket" tickFormatter={(v) => fmt.bucket(v, bucketSeconds)} minTickGap={32} {...axisProps} />
        <YAxis domain={[floor, 100]} tickFormatter={(v) => `${v}%`} width={48} {...axisProps} />
        <Tooltip
          cursor={{ stroke: CHART.axis, strokeDasharray: "3 3" }}
          content={(args: TooltipArgs) => {
            const d = datum<SeriesPoint & { ok?: number }>(args);
            return d ? (
              <ChartTooltipBox
                title={fmt.bucket(d.bucket, Math.min(bucketSeconds, 3600))}
                rows={[
                  { label: "Disponibilidade", value: fmt.percent(d.availability), color: CHART.availability },
                  { label: "Verificações", value: fmt.number(d.checks), color: CHART.axis },
                ]}
              />
            ) : null;
          }}
        />
        <Area
          type="monotone"
          dataKey="availability"
          stroke={CHART.availability}
          strokeWidth={2}
          fill="url(#availability)"
          connectNulls
          activeDot={{ r: 4, strokeWidth: 2, stroke: CHART.surface }}
          dot={false}
        />
      </AreaChart>
    </ResponsiveContainer>
  );
}

export function ResponseTimeChart({ data, bucketSeconds }: SeriesChartProps) {
  return (
    <ResponsiveContainer width="100%" height="100%">
      <AreaChart data={data} margin={{ top: 8, right: 16, left: 0, bottom: 0 }}>
        <GradientDef id="latency" color={CHART.latency} />
        <CartesianGrid stroke={CHART.grid} vertical={false} />
        <XAxis dataKey="bucket" tickFormatter={(v) => fmt.bucket(v, bucketSeconds)} minTickGap={32} {...axisProps} />
        <YAxis tickFormatter={(v) => `${v}ms`} width={56} {...axisProps} />
        <Tooltip
          cursor={{ stroke: CHART.axis, strokeDasharray: "3 3" }}
          content={(args: TooltipArgs) => {
            const d = datum<SeriesPoint & { ok?: number }>(args);
            return d ? (
              <ChartTooltipBox
                title={fmt.bucket(d.bucket, Math.min(bucketSeconds, 3600))}
                rows={[{ label: "Tempo médio", value: fmt.ms(d.avg_response_ms), color: CHART.latency }]}
              />
            ) : null;
          }}
        />
        <Area
          type="monotone"
          dataKey="avg_response_ms"
          stroke={CHART.latency}
          strokeWidth={2}
          fill="url(#latency)"
          connectNulls
          activeDot={{ r: 4, strokeWidth: 2, stroke: CHART.surface }}
          dot={false}
        />
      </AreaChart>
    </ResponsiveContainer>
  );
}

export const CHECKS_LEGEND = [
  { label: "Sem falha", color: CHART.success },
  { label: "Com falha", color: CHART.failure },
];

export function ChecksHistoryChart({ data, bucketSeconds }: SeriesChartProps) {
  const rows = data.map((d) => ({ ...d, ok: d.checks - d.failures }));
  return (
    <ResponsiveContainer width="100%" height="100%">
      <BarChart data={rows} margin={{ top: 8, right: 16, left: 0, bottom: 0 }} barCategoryGap="18%" maxBarSize={40}>
        <CartesianGrid stroke={CHART.grid} vertical={false} />
        <XAxis dataKey="bucket" tickFormatter={(v) => fmt.bucket(v, bucketSeconds)} minTickGap={32} {...axisProps} />
        <YAxis allowDecimals={false} width={40} {...axisProps} />
        <Tooltip
          cursor={{ fill: "rgb(255 255 255 / 0.03)" }}
          content={(args: TooltipArgs) => {
            const d = datum<SeriesPoint & { ok?: number }>(args);
            return d ? (
              <ChartTooltipBox
                title={fmt.bucket(d.bucket, Math.min(bucketSeconds, 3600))}
                rows={[
                  { label: "Sem falha", value: fmt.number(d.ok ?? 0), color: CHART.success },
                  { label: "Com falha", value: fmt.number(d.failures), color: CHART.failure },
                ]}
              />
            ) : null;
          }}
        />
        <Bar dataKey="ok" stackId="checks" fill={CHART.success} stroke={CHART.surface} strokeWidth={2} />
        <Bar dataKey="failures" stackId="checks" fill={CHART.failure} stroke={CHART.surface} strokeWidth={2} radius={[4, 4, 0, 0]} />
      </BarChart>
    </ResponsiveContainer>
  );
}
