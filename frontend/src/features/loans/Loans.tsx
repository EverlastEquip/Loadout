import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { api } from "../../api/client";
import type { Loan, Paginated } from "../../api/types";
import { Loading, ErrorView, StatusBadge } from "../../components/ui";

export function Loans() {
  const { data, isLoading, error } = useQuery({
    queryKey: ["loans"],
    queryFn: () => api<Paginated<Loan>>("/loans/"),
  });

  if (isLoading) return <Loading />;
  if (error) return <ErrorView error={error} />;

  return (
    <>
      <div className="actions" style={{ justifyContent: "space-between" }}>
        <h1>Udlejninger</h1>
        <Link to="/loans/new" role="button">
          Ny udlejning
        </Link>
      </div>
      <table>
        <thead>
          <tr>
            <th>Kode</th>
            <th>Art</th>
            <th>Status</th>
            <th>Kunde / job</th>
            <th>Forventet retur</th>
          </tr>
        </thead>
        <tbody>
          {data!.results.map((l) => {
            const overdue = l.status === "overdue" || l.is_overdue;
            return (
              <tr key={l.id}>
                <td>
                  <Link to={`/loans/${l.id}`}>{l.code}</Link>
                </td>
                <td>{l.kind_display}</td>
                <td>
                  <StatusBadge status={overdue ? "overdue" : l.status} label={l.status_display} />
                  {overdue && l.status !== "overdue" && <small> (overskredet)</small>}
                </td>
                <td>{l.customer_name ?? l.job_reference ?? "–"}</td>
                <td>{l.due_at ? l.due_at.slice(0, 16).replace("T", " ") : "–"}</td>
              </tr>
            );
          })}
          {data!.results.length === 0 && (
            <tr>
              <td colSpan={5}>Ingen udlejninger.</td>
            </tr>
          )}
        </tbody>
      </table>
    </>
  );
}
