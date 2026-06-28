import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useParams } from "react-router-dom";
import { api } from "../../api/client";
import type { PickList } from "../../api/types";
import { Loading, ErrorView } from "../../components/ui";
import { StatusHeader } from "../../components/StatusHeader";

export function PickListDetail() {
  const { id } = useParams();
  const qc = useQueryClient();
  const [title, setTitle] = useState<string | null>(null);
  const pl = useQuery({ queryKey: ["pick-list", id], queryFn: () => api<PickList>(`/pick-lists/${id}/`) });
  const refresh = () => qc.invalidateQueries({ queryKey: ["pick-list", id] });

  const markPicked = useMutation({
    mutationFn: () => api(`/pick-lists/${id}/mark-picked/`, { method: "POST" }),
    onSuccess: refresh,
  });
  const saveTitle = useMutation({
    mutationFn: (value: string) => api(`/pick-lists/${id}/`, { method: "PATCH", body: { title: value } }),
    onSuccess: () => { setTitle(null); refresh(); },
  });

  if (pl.isLoading) return <Loading />;
  if (pl.error) return <ErrorView error={pl.error} />;
  const p = pl.data!;
  const pickedCount = p.lines.filter((l) => l.picked).length;
  const editable = p.status !== "completed";

  const actions = (
    <>
      <a role="button" href={`/api/pick-lists/${p.id}/pdf/`} target="_blank" rel="noreferrer">Download PDF</a>
      <button className="secondary" onClick={() => markPicked.mutate()} aria-busy={markPicked.isPending}>
        Markér alt som plukket
      </button>
      {editable && (
        <button className="secondary outline" onClick={() => setTitle(p.title)}>Rediger titel</button>
      )}
    </>
  );

  return (
    <>
      <p><Link to="/picklists">&larr; Pluklister</Link></p>
      <StatusHeader
        title={`${p.number} – ${p.title}`}
        status={p.status}
        statusLabel={p.status_display}
        facts={[
          { label: "Art", value: p.kind_display },
          { label: "Linjer", value: p.lines.length },
          { label: "Plukket", value: `${pickedCount} / ${p.lines.length}` },
        ]}
        actions={actions}
      />

      {title !== null && (
        <article>
          <label>Titel<input value={title} onChange={(e) => setTitle(e.target.value)} /></label>
          <div className="actions">
            <button onClick={() => saveTitle.mutate(title)} aria-busy={saveTitle.isPending}>Gem</button>
            <button className="secondary" onClick={() => setTitle(null)}>Annullér</button>
          </div>
        </article>
      )}

      <table>
        <thead><tr><th>Emne</th><th>Antal</th><th>Plukket</th></tr></thead>
        <tbody>
          {p.lines.map((line) => (
            <tr key={line.id}>
              <td>
                {line.container ? `Kasse #${line.container}` : line.asset ? `Enhed #${line.asset}` : `Type #${line.asset_type}`}
              </td>
              <td>{line.quantity}</td>
              <td>{line.picked ? "✓" : "–"}</td>
            </tr>
          ))}
          {p.lines.length === 0 && <tr><td colSpan={3}>Ingen linjer.</td></tr>}
        </tbody>
      </table>
    </>
  );
}
