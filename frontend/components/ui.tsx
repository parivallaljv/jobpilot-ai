import type { ButtonHTMLAttributes, ReactNode } from "react";

export const cx = (...c: (string | false | null | undefined)[]) => c.filter(Boolean).join(" ");

export function Icon({ name, fill, className }: { name: string; fill?: boolean; className?: string }) {
  return <span aria-hidden className={cx("material-symbols-outlined", fill && "icon-fill", className)}>{name}</span>;
}

const BTN = {
  primary: "bg-primary text-on-primary hover:opacity-90",
  secondary: "border border-outline-variant bg-surface-container-lowest text-on-surface hover:bg-surface-container-low",
  tertiary: "text-primary hover:bg-surface-container-low",
  danger: "text-error hover:bg-error-container",
};

export function Button({ variant = "primary", icon, className, children, ...p }:
  ButtonHTMLAttributes<HTMLButtonElement> & { variant?: keyof typeof BTN; icon?: string }) {
  return (
    <button {...p} className={cx("inline-flex items-center justify-center gap-1.5 rounded-ctl px-3.5 py-2 t-label transition-colors duration-100 ease-out disabled:opacity-50 disabled:pointer-events-none", BTN[variant], className)}>
      {icon && <Icon name={icon} className="!text-[18px]" />}{children}
    </button>
  );
}

export function Card({ children, className, flat }: { children: ReactNode; className?: string; flat?: boolean }) {
  return <section className={cx("rounded-card p-6", flat ? "bg-surface-container-low" : "bg-surface-container-lowest border border-outline-variant", className)}>{children}</section>;
}

export function SectionHead({ title, sub, right }: { title: string; sub?: string; right?: ReactNode }) {
  return (
    <header className="flex flex-wrap items-start justify-between gap-3 mb-4">
      <div><h2 className="t-h2">{title}</h2>{sub && <p className="t-small text-on-surface-variant">{sub}</p>}</div>
      {right && <div className="flex items-center gap-2">{right}</div>}
    </header>
  );
}

const CHIP = {
  matched: "bg-success-container text-on-success-container",
  missing: "bg-error-container text-on-error-container",
  neutral: "bg-surface-container text-on-surface-variant",
  info: "bg-info-container text-on-info-container",
  warning: "bg-warning-container text-on-warning-container",
};
export function Chip({ tone = "neutral", icon, children }: { tone?: keyof typeof CHIP; icon?: string; children: ReactNode }) {
  return <span className={cx("inline-flex items-center gap-1 rounded-full px-2.5 py-1 t-label-sm", CHIP[tone])}>{icon && <Icon name={icon} fill className="!text-[14px]" />}{children}</span>;
}

const BANNER = {
  info: ["bg-info-container text-on-info-container", "info"], warning: ["bg-warning-container text-on-warning-container", "warning"],
  error: ["bg-error-container text-on-error-container", "error"], success: ["bg-success-container text-on-success-container", "check_circle"],
};
export function Banner({ tone = "info", title, children }: { tone?: keyof typeof BANNER; title?: string; children?: ReactNode }) {
  return (
    <div role={tone === "error" ? "alert" : "status"} className={cx("flex gap-3 rounded-card p-4 t-body", BANNER[tone][0])}>
      <Icon name={BANNER[tone][1]} fill className="mt-0.5" />
      <div>{title && <p className="t-label">{title}</p>}{children}</div>
    </div>
  );
}

/** Persistent "AI is working" indicator: AI calls take 10-120 s, so this must be visible and non-blocking. */
export function AiProgress({ label }: { label: string }) {
  return <Banner tone="info"><span className="flex items-center gap-2"><Icon name="progress_activity" className="spin" />{label} <span className="text-on-surface-variant">AI calls take 10–120 s; you can keep navigating.</span></span></Banner>;
}

export function Tabs<T extends string>({ tabs, value, onChange }: { tabs: { id: T; label: string }[]; value: T; onChange: (v: T) => void }) {
  return (
    <div role="tablist" className="flex gap-1 border-b border-outline-variant overflow-x-auto">
      {tabs.map((t) => (
        <button key={t.id} role="tab" aria-selected={value === t.id} onClick={() => onChange(t.id)}
          className={cx("px-4 py-2.5 t-label whitespace-nowrap border-b-2 -mb-px transition-colors duration-100", value === t.id ? "border-primary text-primary" : "border-transparent text-on-surface-variant hover:text-on-surface")}>{t.label}</button>
      ))}
    </div>
  );
}

const BAND: Record<string, { tone: keyof typeof CHIP; label: string }> = {
  priority: { tone: "matched", label: "Priority match" }, recommended: { tone: "info", label: "Recommended" },
  normal: { tone: "warning", label: "Normal" }, low: { tone: "missing", label: "Low match" },
};
export function ScoreBadge({ score, rec }: { score: number | null; rec?: string }) {
  if (score == null) return <Chip>Not analyzed</Chip>;
  const b = BAND[rec ?? ""] ?? BAND.normal;
  return <Chip tone={b.tone}><span className="t-mono">{Math.round(score)}</span> · {b.label}</Chip>;
}

export function Empty({ icon, title, children }: { icon: string; title: string; children?: ReactNode }) {
  return (
    <div className="flex flex-col items-center text-center gap-2 py-14 text-on-surface-variant">
      <Icon name={icon} className="!text-[36px] text-outline" /><p className="t-title text-on-surface">{title}</p><p className="max-w-sm">{children}</p>
    </div>
  );
}

export const inputCls = "w-full rounded-ctl border border-outline-variant bg-surface-container-lowest px-3 py-2 t-body text-on-surface placeholder:text-outline focus:border-primary";
export const fmtDate = (s: string | null) => (s ? new Date(s).toLocaleDateString(undefined, { month: "short", day: "numeric", year: "numeric" }) : "–");
