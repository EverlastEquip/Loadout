import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useParams } from "react-router-dom";
import { api } from "../../api/client";
import type { Loan, PickList } from "../../api/types";
import { Loading, ErrorView } from "../../components/ui";
import { StatusHeader } from "../../components/StatusHeader";

export function LoanDetail() {
  const { id } = useParams();
  const qc = useQueryClient();
  const [notes, setNotes] = useState<string | null>(null);

  const loan = useQuery({ queryKey: ["loan", id], queryFn: () => api<Loan>(`/loans/${id}/`) });
  const refresh = () => qc.invalidateQueries({ queryKey: ["loan", id] });

  const checkOut = useMutation({
    mutationFn: () => api(`/loans/${id}/check-out/`, { method: "POST" }),
    onSuccess: refresh,
  });
  const returnLoan = useMutation({
    mutationFn: () => api(`/loans/${id}/return/`, { method: "POST" }),
    onSuccess: refresh,
  });
  const makePicklist = useMutation({
    mutationFn: () => api<PickList>("/pick-lists/", { method: "POST", body: { from_loan: Number(id) } }),
    onSuccess: (pl) => window.open(`/api/pick-lists/${pl.id}/pdf/`, "_blank"),
  });
  const saveNotes = useMutation({
    mutationFn: (value: string) => api(`/loans/${id}/`, { method: "PATCH", body: { notes: value } }),
    onSuccess: () => { setNotes(null); refresh(); },
  });

  if (loan.isLoading) return <Loading />;
  if (loan.error) return <ErrorView error={loan.error} />;
  const l = loan.data!;
  const overdue = l.status === "overdue" || l.is_overdue;

  const actions = (
    <>
      {l.status === "reserved" && (
        <button onClick={() => checkOut.mutate()} aria-busy={checkOut.isPending}>Udlever</button>
      )}
      {(l.status === "out" || l.status === "overdue") && (
        <button onClick={() => returnLoan.mutate()} aria-busy={returnLoan.isPending}>Registrér retur</button>
      )}
      <button className="secondary" onClick={() => makePicklist.mutate()} aria-busy={makePicklist.isPending}>
        Generér plukliste (PDF)
      </button>
    </>
  );

  return (
    <>
      <p><Link to="/loans">&larr; Udlejninger</Link></p>
      <StatusHeader
        title={`Udlejning ${l.number}`}
        status={overdue ? "overdue" : l.status}
        statusLabel={l.status_display + (overdue && l.status !== "overdue" ? " (overskredet)" : "")}
        facts={[
          { label: "Kunde / job", value: l.customer_name ?? l.job_reference ?? "–" },
          { label: "Forventet retur", value: l.due_at ? l.due_at.slice(0, 16).replace("T", " ") : "–" },
          { label: "Linjer", value: l.lines.length },
        ]}
        actions={actions}
      />
      {checkOut.error && <ErrorView error={checkOut.error} />}
      {returnLoan.error && <ErrorView error={returnLoan.error} />}

      <h2>Linjer</h2>
      <ul>
        {l.lines.map((line) => (
          <li key={line.id}>
            {line.container ? (
              <Link to={`/containers/${line.container}`}>Kasse {line.container_code}</Link>
            ) : line.asset ? (
              <Link to={`/assets/${line.asset}`}>Enhed {line.asset_number}</Link>
            ) : (
              <>
                {line.quantity}× {line.asset_type_name}{" "}
                {line.tracking_mode === "bulk" ? "(bulk)" : "(per enhed)"}
                {line.allocated_numbers.length > 0 && (
                  <small> — tildelt: {line.allocated_numbers.join(", ")}</small>
                )}
              </>
            )}
          </li>
        ))}
        {l.lines.length === 0 && <li>Ingen linjer.</li>}
      </ul>

      <h2>Noter</h2>
      {notes === null ? (
        <p>
          {l.notes || <em>Ingen noter.</em>}{" "}
          <button className="secondary outline" onClick={() => setNotes(l.notes)}>Rediger</button>
        </p>
      ) : (
        <>
          <textarea value={notes} rows={3} onChange={(e) => setNotes(e.target.value)} />
          <div className="actions">
            <button onClick={() => saveNotes.mutate(notes)} aria-busy={saveNotes.isPending}>Gem</button>
            <button className="secondary" onClick={() => setNotes(null)}>Annullér</button>
          </div>
        </>
      )}
    </>
  );
}
