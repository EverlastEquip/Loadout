import type { ReactNode } from "react";
import { StatusBadge } from "./ui";

export interface Fact {
  label: string;
  value: ReactNode;
}

// Consistent status-overview header for loan/container/pick-list detail pages
// (MS11 §7): status badge + key facts + primary actions, all at the top.
export function StatusHeader({
  title,
  status,
  statusLabel,
  facts,
  actions,
}: {
  title: string;
  status: string;
  statusLabel: string;
  facts: Fact[];
  actions?: ReactNode;
}) {
  return (
    <article>
      <hgroup>
        <h1>{title}</h1>
        <p>
          <StatusBadge status={status} label={statusLabel} />
        </p>
      </hgroup>

      <div className="grid">
        {facts.map((f) => (
          <div key={f.label}>
            <small>{f.label}</small>
            <br />
            <strong>{f.value}</strong>
          </div>
        ))}
      </div>

      {actions && <div className="actions" style={{ marginTop: "1rem" }}>{actions}</div>}
    </article>
  );
}
