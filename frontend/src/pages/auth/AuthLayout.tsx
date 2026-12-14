import { Activity, BellRing, ShieldCheck } from "lucide-react";
import type { ReactNode } from "react";

import { Logo } from "@/components/common/Logo";

const FEATURES = [
  { icon: Activity, title: "Verificações automáticas", text: "Checagens HTTP periódicas com latência, status e erros registrados." },
  { icon: BellRing, title: "Incidentes e alertas", text: "Falhas consecutivas abrem incidentes e geram notificações." },
  { icon: ShieldCheck, title: "Seguro por padrão", text: "Proteção contra SSRF, senhas com Argon2 e dados isolados por conta." },
];

export function AuthLayout({ title, subtitle, children, footer }: { title: string; subtitle: string; children: ReactNode; footer?: ReactNode }) {
  return (
    <div className="grid min-h-dvh lg:grid-cols-[1.05fr_1fr]">
      <section className="relative hidden overflow-hidden border-r border-border bg-sidebar lg:flex lg:flex-col lg:justify-between lg:p-12">
        <div className="absolute inset-0 bg-grid [mask-image:radial-gradient(ellipse_at_30%_40%,black,transparent_75%)]" />
        <div className="absolute -left-32 top-1/3 size-[28rem] rounded-full bg-primary/20 blur-[120px]" />
        <div className="absolute -bottom-24 right-0 size-80 rounded-full bg-indigo-500/10 blur-[100px]" />
        <Logo className="relative" />

        <div className="relative max-w-md">
          <svg viewBox="0 0 400 80" className="mb-10 w-full" fill="none" aria-hidden>
            <path d="M0 45h90l14-30 22 55 18-40 12 15h244" stroke="url(#pulse)" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" />
            <defs>
              <linearGradient id="pulse" x1="0" x2="400" y1="0" y2="0" gradientUnits="userSpaceOnUse">
                <stop stopColor="#8B5CF6" stopOpacity="0" />
                <stop offset="0.35" stopColor="#8B5CF6" />
                <stop offset="0.7" stopColor="#22C55E" />
                <stop offset="1" stopColor="#22C55E" stopOpacity="0" />
              </linearGradient>
            </defs>
          </svg>
          <h2 className="text-3xl font-semibold leading-tight tracking-tight">
            Saiba que sua API caiu <span className="bg-gradient-to-r from-violet-300 to-indigo-300 bg-clip-text text-transparent">antes dos seus usuários.</span>
          </h2>
          <ul className="mt-10 space-y-6">
            {FEATURES.map(({ icon: Icon, title, text }) => (
              <li key={title} className="flex gap-4">
                <span className="grid size-10 shrink-0 place-items-center rounded-xl border border-border bg-card">
                  <Icon className="size-[18px] text-violet-300" />
                </span>
                <div>
                  <p className="text-sm font-medium">{title}</p>
                  <p className="mt-0.5 text-sm text-muted">{text}</p>
                </div>
              </li>
            ))}
          </ul>
        </div>
        <p className="relative text-xs text-subtle">PulseMonitor · Plataforma de monitoramento de APIs</p>
      </section>

      <section className="flex items-center justify-center px-6 py-12">
        <div className="w-full max-w-sm animate-fade-in">
          <Logo className="mb-10 lg:hidden" />
          <h1 className="text-2xl font-semibold tracking-tight">{title}</h1>
          <p className="mt-1.5 text-sm text-muted">{subtitle}</p>
          <div className="mt-8">{children}</div>
          {footer && <div className="mt-8 text-center text-sm text-muted">{footer}</div>}
        </div>
      </section>
    </div>
  );
}

export function FormError({ message }: { message: string | null }) {
  if (!message) return null;
  return (
    <div role="alert" className="rounded-lg border border-danger/30 bg-danger/10 px-3.5 py-2.5 text-sm text-danger">
      {message}
    </div>
  );
}
