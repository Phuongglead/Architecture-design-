// Small presentational primitives for the Paper & Ink kit.
import type { CSSProperties, ReactNode } from "react";

/* ---------- status badge ---------- */
type BadgeTone =
  | "draft"
  | "pub"
  | "pending"
  | "approved"
  | "accent"
  | "info"
  | "bad";

const BADGE_PIP: Partial<Record<BadgeTone, string>> = {
  pub: "var(--good)",
  approved: "var(--good)",
  pending: "var(--warn)",
  bad: "var(--bad)",
};

export function Badge({
  tone = "draft",
  pip = false,
  children,
}: {
  tone?: BadgeTone;
  pip?: boolean;
  children: ReactNode;
}) {
  return (
    <span className={`badge b-${tone}`}>
      {pip && (
        <span className="pip" style={{ background: BADGE_PIP[tone] ?? "currentColor" }} />
      )}
      {children}
    </span>
  );
}

/* ---------- linear progress ---------- */
export function Bar({
  value,
  good = false,
  className = "",
}: {
  value: number;
  good?: boolean;
  className?: string;
}) {
  const pct = Math.max(0, Math.min(100, value));
  return (
    <div className={`bar ${good ? "good" : ""} ${className}`}>
      <i style={{ width: `${pct}%` }} />
    </div>
  );
}

/* ---------- circular progress ---------- */
export function Ring({
  value,
  size = 64,
  stroke = 6,
  label,
}: {
  value: number;
  size?: number;
  stroke?: number;
  label?: ReactNode;
}) {
  const pct = Math.max(0, Math.min(100, value));
  const r = (size - stroke) / 2;
  const c = 2 * Math.PI * r;
  const off = c * (1 - pct / 100);
  return (
    <div style={{ position: "relative", width: size, height: size }}>
      <svg className="progress-ring" width={size} height={size} style={{ display: "block" }}>
        <circle
          cx={size / 2}
          cy={size / 2}
          r={r}
          fill="none"
          stroke="var(--paper-2)"
          strokeWidth={stroke}
        />
        <circle
          cx={size / 2}
          cy={size / 2}
          r={r}
          fill="none"
          stroke="var(--accent)"
          strokeWidth={stroke}
          strokeDasharray={c}
          strokeDashoffset={off}
          style={{ transition: "stroke-dashoffset 0.6s ease" }}
        />
      </svg>
      <div
        style={{
          position: "absolute",
          inset: 0,
          display: "grid",
          placeItems: "center",
          fontFamily: "var(--mono)",
          fontVariantNumeric: "tabular-nums",
          fontWeight: 600,
          fontSize: size * 0.26,
        }}
      >
        {label ?? `${Math.round(pct)}`}
      </div>
    </div>
  );
}

/* ---------- stat block ---------- */
export function Stat({
  value,
  label,
  className = "",
}: {
  value: ReactNode;
  label: string;
  className?: string;
}) {
  return (
    <div className={`stat ${className}`}>
      <span className="v tnum">{value}</span>
      <span className="l">{label}</span>
    </div>
  );
}

/* ---------- skeleton ---------- */
export function Skeleton({
  w = "100%",
  h = 14,
  className = "",
  style,
}: {
  w?: number | string;
  h?: number | string;
  className?: string;
  style?: CSSProperties;
}) {
  return (
    <div
      className={`skel ${className}`}
      style={{ width: w, height: h, ...style }}
    />
  );
}

export function Spinner({ className = "" }: { className?: string }) {
  return <span className={`spinner ${className}`} />;
}

/* ---------- empty state ---------- */
export function Empty({
  title,
  hint,
  action,
}: {
  title: string;
  hint?: string;
  action?: ReactNode;
}) {
  return (
    <div className="empty">
      <div className="serif">{title}</div>
      {hint && <p style={{ maxWidth: "42ch", margin: "0 auto" }}>{hint}</p>}
      {action && <div style={{ marginTop: 18 }}>{action}</div>}
    </div>
  );
}
