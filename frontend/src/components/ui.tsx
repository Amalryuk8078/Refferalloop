"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { ApiError } from "@/lib/api";

export function Icon({ name, filled, className = "" }: { name: string; filled?: boolean; className?: string }) {
  return (
    <span aria-hidden="true" className={`material-symbols-outlined ${filled ? "icon-filled" : ""} ${className}`}>
      {name}
    </span>
  );
}

export function Chip({
  active,
  onClick,
  children,
}: {
  active?: boolean;
  onClick?: () => void;
  children: React.ReactNode;
}) {
  return (
    <button
      type="button"
      aria-pressed={!!active}
      onClick={onClick}
      className={`shrink-0 inline-flex items-center gap-1 px-3.5 py-1.5 rounded-full text-label font-semibold transition-colors ${
        active
          ? "bg-primary text-on-primary"
          : "bg-surface-lowest border border-outline-variant text-on-surface hover:bg-surface-low"
      }`}
    >
      {children}
    </button>
  );
}

export function ChipRow({ children, label }: { children: React.ReactNode; label: string }) {
  return (
    <div role="group" aria-label={label} className="flex items-center gap-2 overflow-x-auto no-scrollbar pb-1">
      {children}
    </div>
  );
}

type Tone = "neutral" | "secondary" | "success" | "warning" | "error";
const TONES: Record<Tone, string> = {
  neutral: "bg-surface-container text-on-surface-variant",
  secondary: "bg-secondary-container text-on-secondary-container",
  success: "bg-success-container text-on-success-container",
  warning: "bg-warning-container text-on-warning-container",
  error: "bg-error-container text-on-error-container",
};

export function Badge({ tone = "neutral", children, className = "" }: { tone?: Tone; children: React.ReactNode; className?: string }) {
  return (
    <span className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-sm font-mono text-[11px] leading-4 font-medium uppercase tracking-wide ${TONES[tone]} ${className}`}>
      {children}
    </span>
  );
}

/** Company-specific verification badge — always tied to one company membership. */
export function VerifiedBadge({ label, former }: { label: string; former?: boolean }) {
  return (
    <span
      className={`inline-flex items-center gap-1 text-body-sm font-semibold ${former ? "text-on-surface-variant" : "text-secondary"}`}
      title="Verified via official company email. The email itself is never shown."
    >
      <Icon name="verified" filled className="text-[15px]" />
      {label}
    </span>
  );
}

export function Card({ children, className = "", as: Tag = "article" }: { children: React.ReactNode; className?: string; as?: "article" | "section" | "div" }) {
  return (
    <Tag className={`p-5 rounded-xl bg-surface-lowest border border-outline-variant flex flex-col gap-3 ${className}`}>
      {children}
    </Tag>
  );
}

export function Avatar({ text, tone = "primary" }: { text: string; tone?: "primary" | "secondary" | "tertiary" }) {
  const bg = tone === "secondary" ? "bg-secondary text-on-secondary" : tone === "tertiary" ? "bg-tertiary text-on-tertiary" : "bg-primary text-on-primary";
  return (
    <span className={`w-9 h-9 shrink-0 rounded-full ${bg} flex items-center justify-center font-headline text-label font-bold`}>
      {text}
    </span>
  );
}

export function Monogram({ text, color, size = "md" }: { text: string; color?: string; size?: "md" | "lg" }) {
  const dims = size === "lg" ? "w-16 h-16 rounded-xl text-[18px]" : "w-11 h-11 rounded-lg text-[13px]";
  return (
    <span
      className={`${dims} shrink-0 bg-primary text-on-primary flex items-center justify-center font-headline font-bold`}
      style={color ? { backgroundColor: color, color: "#fff" } : undefined}
    >
      {text}
    </span>
  );
}

type BtnVariant = "primary" | "secondary" | "outline" | "ghost" | "danger";
const BTN: Record<BtnVariant, string> = {
  primary: "bg-primary text-on-primary hover:opacity-90",
  secondary: "bg-secondary text-on-secondary hover:opacity-90",
  outline: "bg-surface-lowest border border-outline-variant text-on-surface hover:bg-surface-low",
  ghost: "text-on-surface-variant hover:bg-surface-low",
  danger: "bg-error-container text-on-error-container hover:opacity-90",
};

export function Button({
  variant = "primary",
  className = "",
  ...props
}: React.ButtonHTMLAttributes<HTMLButtonElement> & { variant?: BtnVariant }) {
  return (
    <button
      type="button"
      {...props}
      className={`inline-flex items-center justify-center gap-1.5 h-10 px-4 rounded-lg text-[14px] font-semibold transition disabled:opacity-50 disabled:cursor-not-allowed ${BTN[variant]} ${className}`}
    />
  );
}

export function ButtonLink({ href, variant = "primary", className = "", children }: { href: string; variant?: BtnVariant; className?: string; children: React.ReactNode }) {
  return (
    <Link href={href} className={`inline-flex items-center justify-center gap-1.5 h-10 px-4 rounded-lg text-[14px] font-semibold transition ${BTN[variant]} ${className}`}>
      {children}
    </Link>
  );
}

const inputCls =
  "w-full rounded-lg border border-outline-variant bg-surface-lowest px-3 py-2.5 text-body text-on-surface placeholder:text-outline focus:outline-none focus:border-secondary";

export function Field({
  label,
  hint,
  children,
}: {
  label: string;
  hint?: string;
  children: React.ReactNode;
}) {
  return (
    <label className="flex flex-col gap-1.5">
      <span className="text-label font-semibold text-on-surface">{label}</span>
      {children}
      {hint && <span className="text-body-sm text-on-surface-variant">{hint}</span>}
    </label>
  );
}

export function Input(props: React.InputHTMLAttributes<HTMLInputElement>) {
  return <input {...props} className={`${inputCls} ${props.className ?? ""}`} />;
}

export function Textarea(props: React.TextareaHTMLAttributes<HTMLTextAreaElement>) {
  return <textarea rows={4} {...props} className={`${inputCls} resize-y ${props.className ?? ""}`} />;
}

export function Select(props: React.SelectHTMLAttributes<HTMLSelectElement>) {
  return <select {...props} className={`${inputCls} ${props.className ?? ""}`} />;
}

export function Alert({ tone = "error", children }: { tone?: "error" | "success" | "warning" | "info"; children: React.ReactNode }) {
  const cls = {
    error: "bg-error-container text-on-error-container",
    success: "bg-success-container text-on-success-container",
    warning: "bg-warning-container text-on-warning-container",
    info: "bg-secondary-container text-on-secondary-container",
  }[tone];
  const icon = { error: "error", success: "check_circle", warning: "warning", info: "info" }[tone];
  return (
    <div role={tone === "error" ? "alert" : "status"} className={`flex gap-2 items-start p-3 rounded-lg text-body ${cls}`}>
      <Icon name={icon} className="text-[18px] mt-px" />
      <div className="min-w-0">{children}</div>
    </div>
  );
}

export function Empty({ icon, title, children }: { icon: string; title: string; children?: React.ReactNode }) {
  return (
    <div className="flex flex-col items-center text-center gap-2 py-12 px-4 rounded-xl border border-dashed border-outline-variant bg-surface-lowest">
      <Icon name={icon} className="text-[32px] text-outline" />
      <p className="font-headline text-title-sm font-semibold">{title}</p>
      {children && <div className="text-body text-on-surface-variant max-w-sm">{children}</div>}
    </div>
  );
}

export function Skeleton({ rows = 3 }: { rows?: number }) {
  return (
    <div className="flex flex-col gap-3" aria-busy="true" aria-label="Loading">
      {Array.from({ length: rows }).map((_, i) => (
        <div key={i} className="h-28 rounded-xl bg-surface-container animate-pulse" />
      ))}
    </div>
  );
}

export function PageHeader({ title, subtitle, action }: { title: string; subtitle?: string; action?: React.ReactNode }) {
  return (
    <section className="flex flex-col sm:flex-row sm:items-end justify-between gap-3">
      <div className="min-w-0">
        <h1 className="font-headline text-[24px] sm:text-[28px] leading-tight font-bold tracking-tight">{title}</h1>
        {subtitle && <p className="mt-1 text-[14px] text-on-surface-variant">{subtitle}</p>}
      </div>
      {action}
    </section>
  );
}

export function Stat({ label, value, accent }: { label: string; value: React.ReactNode; accent?: boolean }) {
  return (
    <div>
      <p className="font-mono text-[11px] font-medium uppercase text-on-surface-variant">{label}</p>
      <p className={`font-mono text-mono font-medium tabular-nums ${accent ? "text-secondary" : "text-on-surface"}`}>{value}</p>
    </div>
  );
}

export function RatingPill({ value }: { value: number | null | undefined }) {
  if (value == null) return null;
  return (
    <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-secondary-container text-on-secondary-container shrink-0">
      <Icon name="star" filled className="text-[15px]" />
      <span className="font-mono text-mono tabular-nums">{value.toFixed(1)}</span>
    </span>
  );
}

/** Data loader hook with error + reload. */
export function useLoad<T>(loader: () => Promise<T>, deps: unknown[]) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [tick, setTick] = useState(0);
  useEffect(() => {
    let alive = true;
    setLoading(true);
    loader()
      .then((d) => alive && (setData(d), setError(null)))
      .catch((e: unknown) => alive && setError(e instanceof ApiError ? e.message : "Failed to load."))
      .finally(() => alive && setLoading(false));
    return () => {
      alive = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, tick]);
  return { data, error, loading, reload: () => setTick((t) => t + 1), setData };
}

export function errText(e: unknown): string {
  return e instanceof ApiError ? e.message : "Something went wrong. Please try again.";
}

/** Site layout: main column (8/12) with an optional sticky right sidebar (4/12) on large screens. */
export function WithSidebar({ children, aside }: { children: React.ReactNode; aside?: React.ReactNode }) {
  if (!aside) return <div className="flex flex-col gap-4">{children}</div>;
  return (
    <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
      <div className="lg:col-span-8 min-w-0 flex flex-col gap-4">{children}</div>
      <aside className="hidden lg:flex lg:col-span-4 flex-col gap-4 sticky top-22">{aside}</aside>
    </div>
  );
}

export function SideCard({ title, children, action }: { title: string; children: React.ReactNode; action?: React.ReactNode }) {
  return (
    <section className="rounded-xl bg-surface-lowest border border-outline-variant p-5 flex flex-col gap-3">
      <div className="flex items-center justify-between gap-2">
        <h2 className="font-headline text-[15px] font-semibold">{title}</h2>
        {action}
      </div>
      {children}
    </section>
  );
}
