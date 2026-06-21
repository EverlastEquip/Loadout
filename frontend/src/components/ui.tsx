import type { ReactNode } from "react";

export function Loading({ label = "Henter…" }: { label?: string }) {
  return <article aria-busy="true">{label}</article>;
}

export function ErrorView({ error }: { error: unknown }) {
  const message = error instanceof Error ? error.message : "Ukendt fejl";
  return (
    <article style={{ borderColor: "var(--pico-del-color)" }}>
      <strong>Fejl:</strong> {message}
    </article>
  );
}

export function Placeholder({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <article>
      <h2>{title}</h2>
      {children ?? <p>Bygges i en kommende delmilestone.</p>}
    </article>
  );
}

export function StatusBadge({ status, label }: { status: string; label: string }) {
  const color =
    status === "available"
      ? "var(--pico-ins-color)"
      : status === "faulty" || status === "overdue"
        ? "var(--pico-del-color)"
        : "var(--pico-muted-color)";
  return <small style={{ color }}>{label}</small>;
}
