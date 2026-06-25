import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useParams } from "react-router-dom";
import { api } from "../../api/client";
import type { Loan, PickList } from "../../api/types";
import { Loading, ErrorView, StatusBadge } from "../../components/ui";

export function LoanDetail() {
  const { id } = useParams();
  const qc = useQueryClient();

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
    mutationFn: () =>
      api<PickList>("/pick-lists/", { method: "POST", body: { from_loan: Number(id) } }),
    onSuccess: (pl) => window.open(`/api/pick-lists/${pl.id}/pdf/`, "_blank"),
  });

  if (loan.isLoading) return <Loading />;
  if (loan.error) return <ErrorView error={loan.error} />;
  const l = loan.data!;
  const overdue = l.status === "overdue" || l.is_overdue;

  return (
    <>
      <p>
        <Link to="/loans">&larr; Udlejninger</Link>
      </p>
      <hgroup>
        <h1>{l.code}</h1>
        <p>
          <StatusBadge status={overdue ? "overdue" : l.status} label={l.status_display} />
          {overdue && l.status !== "overdue" && <small> (overskredet)</small>} · {l.kind_display}
        </p>
      </hgroup>

      <div className="actions">
        {l.status === "reserved" && (
          <button onClick={() => checkOut.mutate()} aria-busy={checkOut.isPending}>
            Udlever
          </button>
        )}
        {(l.status === "out" || l.status === "overdue") && (
          <button onClick={() => returnLoan.mutate()} aria-busy={returnLoan.isPending}>
            Registrér retur
          </button>
        )}
        <button className="secondary" onClick={() => makePicklist.mutate()} aria-busy={makePicklist.isPending}>
          Generér plukliste (PDF)
        </button>
      </div>
      {checkOut.error && <ErrorView error={checkOut.error} />}
      {returnLoan.error && <ErrorView error={returnLoan.error} />}

      <article>
        <dl>
          {l.customer_name && (
            <>
              <dt>Kunde</dt>
              <dd>{l.customer_name}</dd>
            </>
          )}
          {l.job_reference && (
            <>
              <dt>Jobreference</dt>
              <dd>{l.job_reference}</dd>
            </>
          )}
          <dt>Udleveret</dt>
          <dd>{l.checked_out_at ? l.checked_out_at.slice(0, 16).replace("T", " ") : "–"}</dd>
          <dt>Forventet retur</dt>
          <dd>{l.due_at ? l.due_at.slice(0, 16).replace("T", " ") : "–"}</dd>
          <dt>Returneret</dt>
          <dd>{l.returned_at ? l.returned_at.slice(0, 16).replace("T", " ") : "–"}</dd>
        </dl>
      </article>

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
    </>
  );
}
