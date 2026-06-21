import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useParams } from "react-router-dom";
import { api } from "../../api/client";
import type { PickList } from "../../api/types";
import { Loading, ErrorView } from "../../components/ui";

export function PickListDetail() {
  const { id } = useParams();
  const qc = useQueryClient();
  const pl = useQuery({ queryKey: ["pick-list", id], queryFn: () => api<PickList>(`/pick-lists/${id}/`) });

  const markPicked = useMutation({
    mutationFn: () => api(`/pick-lists/${id}/mark-picked/`, { method: "POST" }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["pick-list", id] }),
  });

  if (pl.isLoading) return <Loading />;
  if (pl.error) return <ErrorView error={pl.error} />;
  const p = pl.data!;

  return (
    <>
      <p>
        <Link to="/picklists">&larr; Pluklister</Link>
      </p>
      <hgroup>
        <h1>
          {p.code} – {p.title}
        </h1>
        <p>
          {p.kind_display} · {p.status_display}
        </p>
      </hgroup>

      <div className="actions">
        <a role="button" href={`/api/pick-lists/${p.id}/pdf/`} target="_blank" rel="noreferrer">
          Download PDF
        </a>
        <button className="secondary" onClick={() => markPicked.mutate()} aria-busy={markPicked.isPending}>
          Markér alt som plukket
        </button>
      </div>

      <table>
        <thead>
          <tr>
            <th>Emne</th>
            <th>Antal</th>
            <th>Plukket</th>
          </tr>
        </thead>
        <tbody>
          {p.lines.map((line) => (
            <tr key={line.id}>
              <td>
                {line.container
                  ? `Kasse #${line.container}`
                  : line.asset
                    ? `Enhed #${line.asset}`
                    : `Type #${line.asset_type}`}
              </td>
              <td>{line.quantity}</td>
              <td>{line.picked ? "✓" : "–"}</td>
            </tr>
          ))}
          {p.lines.length === 0 && (
            <tr>
              <td colSpan={3}>Ingen linjer.</td>
            </tr>
          )}
        </tbody>
      </table>
    </>
  );
}
