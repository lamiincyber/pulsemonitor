import { type ClassValue, clsx } from "clsx";
import { formatDistanceToNowStrict } from "date-fns";
import { ptBR } from "date-fns/locale";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

const dateTime = new Intl.DateTimeFormat("pt-BR", { dateStyle: "short", timeStyle: "medium" });
const shortTime = new Intl.DateTimeFormat("pt-BR", { hour: "2-digit", minute: "2-digit" });
const shortDate = new Intl.DateTimeFormat("pt-BR", { day: "2-digit", month: "short" });

export const fmt = {
  percent(value: number | null | undefined, digits = 2) {
    if (value == null) return "—";
    return `${value.toLocaleString("pt-BR", { minimumFractionDigits: digits, maximumFractionDigits: digits })}%`;
  },
  ms(value: number | null | undefined) {
    if (value == null) return "—";
    if (value >= 1000) return `${(value / 1000).toLocaleString("pt-BR", { maximumFractionDigits: 2 })} s`;
    return `${Math.round(value).toLocaleString("pt-BR")} ms`;
  },
  number(value: number | null | undefined) {
    return value == null ? "—" : value.toLocaleString("pt-BR");
  },
  dateTime(value: string | null | undefined) {
    return value ? dateTime.format(new Date(value)) : "—";
  },
  relative(value: string | null | undefined) {
    if (!value) return "nunca";
    return formatDistanceToNowStrict(new Date(value), { addSuffix: true, locale: ptBR });
  },
  bucket(value: string, bucketSeconds: number) {
    const date = new Date(value);
    return bucketSeconds >= 86_400 ? shortDate.format(date) : bucketSeconds >= 21_600
      ? `${shortDate.format(date)} ${shortTime.format(date)}`
      : shortTime.format(date);
  },
  duration(seconds: number) {
    if (seconds < 60) return `${seconds}s`;
    const minutes = Math.floor(seconds / 60);
    const hours = Math.floor(minutes / 60);
    const days = Math.floor(hours / 24);
    if (days) return `${days}d ${hours % 24}h`;
    if (hours) return `${hours}h ${String(minutes % 60).padStart(2, "0")}min`;
    return `${minutes}min`;
  },
  interval(seconds: number) {
    if (seconds % 3600 === 0) return `${seconds / 3600} h`;
    if (seconds % 60 === 0) return `${seconds / 60} min`;
    return `${seconds} s`;
  },
};
