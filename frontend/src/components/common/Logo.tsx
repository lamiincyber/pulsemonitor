import { cn } from "@/lib/utils";

export function LogoMark({ className }: { className?: string }) {
  return (
    <div className={cn("relative grid size-9 place-items-center rounded-xl bg-gradient-to-br from-violet-500 to-indigo-600 shadow-glow", className)}>
      <svg viewBox="0 0 24 24" className="size-5" fill="none" stroke="white" strokeWidth={2.4} strokeLinecap="round" strokeLinejoin="round" aria-hidden>
        <path d="M2 12.5h4l2.5-6 4.5 12 2.5-6H22" />
      </svg>
    </div>
  );
}

export function Logo({ className }: { className?: string }) {
  return (
    <div className={cn("flex items-center gap-2.5", className)}>
      <LogoMark />
      <div className="leading-tight">
        <div className="text-[15px] font-semibold tracking-tight">PulseMonitor</div>
        <div className="text-[10px] font-medium uppercase tracking-[0.18em] text-subtle">API Monitoring</div>
      </div>
    </div>
  );
}
