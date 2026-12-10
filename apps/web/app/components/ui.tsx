"use client";

import { useId, type KeyboardEvent, type ReactNode } from "react";
import { Icon, type IconName } from "./icons";

export function PageHeader({
  eyebrow,
  title,
  description,
  actions,
}: {
  eyebrow?: string;
  title: string;
  description?: ReactNode;
  actions?: ReactNode;
}) {
  return (
    <header className="page-head">
      <div>
        {eyebrow ? <p className="eyebrow">{eyebrow}</p> : null}
        <h1>{title}</h1>
        {description ? <p>{description}</p> : null}
      </div>
      {actions ? <div className="row">{actions}</div> : null}
    </header>
  );
}

export function SectionHead({
  title,
  hint,
  action,
}: {
  title: string;
  hint?: ReactNode;
  action?: ReactNode;
}) {
  return (
    <div className="section-head">
      <div>
        <h2>{title}</h2>
        {hint ? <p>{hint}</p> : null}
      </div>
      {action}
    </div>
  );
}

export function EmptyState({
  icon,
  title,
  children,
  action,
}: {
  icon?: IconName;
  title: string;
  children?: ReactNode;
  action?: ReactNode;
}) {
  return (
    <div className="empty">
      {icon ? <Icon name={icon} size={18} className="dim" /> : null}
      <h3>{title}</h3>
      {children ? <p>{children}</p> : null}
      {action}
    </div>
  );
}

export function Alert({
  tone = "neutral",
  children,
}: {
  tone?: "neutral" | "bad" | "warn" | "ok";
  children: ReactNode;
}) {
  const className =
    tone === "bad"
      ? "alert alert-bad"
      : tone === "warn"
        ? "alert alert-warn"
        : tone === "ok"
          ? "alert alert-ok"
          : "alert";
  return (
    <p className={className} role={tone === "bad" ? "alert" : "status"}>
      {children}
    </p>
  );
}

const tones: Record<string, string> = {
  ready: "badge badge-ok",
  completed: "badge badge-ok",
  ok: "badge badge-ok",
  success: "badge badge-ok",
  supported: "badge badge-ok",
  verified: "badge badge-ok",
  allowed: "badge badge-ok",
  queued: "badge badge-info",
  running: "badge badge-info",
  in_progress: "badge badge-info",
  pending: "badge badge-info",
  processing: "badge badge-info",
  partial: "badge badge-warn",
  needs_review: "badge badge-warn",
  disputed: "badge badge-warn",
  contradicted: "badge badge-bad",
  failed: "badge badge-bad",
  error: "badge badge-bad",
  denied: "badge badge-bad",
  cancelled: "badge badge-bad",
  cancelled_dependency: "badge badge-bad",
};

export function StatusBadge({
  status,
  label,
}: {
  status: string;
  label?: string;
}) {
  const className = tones[status] ?? "badge";
  return (
    <span className={className}>{label ?? status.replaceAll("_", " ")}</span>
  );
}

export function Skeleton({ width = "100%" }: { width?: string }) {
  return (
    <span
      className="skeleton"
      style={{ display: "block", width }}
      aria-hidden="true"
    />
  );
}

export function Loading({ label = "Loading" }: { label?: string }) {
  return (
    <p className="row small dim" role="status">
      <Icon name="spinner" className="spin" size={14} />
      {label}…
    </p>
  );
}

type TabItem = { id: string; label: string; hint?: string };

export function Tabs({
  items,
  value,
  onChange,
  label,
}: {
  items: TabItem[];
  value: string;
  onChange: (id: string) => void;
  label: string;
}) {
  const base = useId();

  function onKeyDown(event: KeyboardEvent<HTMLDivElement>) {
    const index = items.findIndex((item) => item.id === value);
    if (event.key !== "ArrowRight" && event.key !== "ArrowLeft") return;
    event.preventDefault();
    const delta = event.key === "ArrowRight" ? 1 : -1;
    const next = items[(index + delta + items.length) % items.length];
    onChange(next.id);
    document.getElementById(`${base}-${next.id}`)?.focus();
  }

  return (
    <div
      className="tabs"
      role="tablist"
      aria-label={label}
      onKeyDown={onKeyDown}
    >
      {items.map((item) => {
        const selected = item.id === value;
        return (
          <button
            key={item.id}
            id={`${base}-${item.id}`}
            type="button"
            role="tab"
            className="tab"
            aria-selected={selected}
            tabIndex={selected ? 0 : -1}
            title={item.hint}
            onClick={() => onChange(item.id)}
          >
            {item.label}
          </button>
        );
      })}
    </div>
  );
}

export function KeyValue({ rows }: { rows: [string, ReactNode][] }) {
  return (
    <dl className="kv">
      {rows.map(([label, value]) => (
        <div key={label} style={{ display: "contents" }}>
          <dt>{label}</dt>
          <dd>{value}</dd>
        </div>
      ))}
    </dl>
  );
}
