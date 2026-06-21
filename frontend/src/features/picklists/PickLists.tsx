import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { api } from "../../api/client";
import type { Paginated, PickList } from "../../api/types";
import { Loading, ErrorView } from "../../components/ui";

export function PickLists() {
  const { data, isLoading, error } = useQuery({
    queryKey: ["pick-lists"],
    queryFn: () => api<Paginated<PickList>>("/pick-lists/"),
  });

  if (isLoading) return <Loading />;
  if (error) return <ErrorView error={error} />;

  return (
    <>
      <div className="actions" style={{ justifyContent: "space-between" }}>
        <h1>Pluklister</h1>
        <Link to="/picklists/new" role="button">
          Ny plukliste
        </Link>
      </div>
      <table>
        <thead>
          <tr>
            <th>Kode</th>
            <th>Titel</th>
            <th>Art</th>
            <th>Status</th>
            <th>Oprettet</th>
          </tr>
        </thead>
        <tbody>
          {data!.results.map((p) => (
            <tr key={p.id}>
              <td>
                <Link to={`/picklists/${p.id}`}>{p.code}</Link>
              </td>
              <td>{p.title}</td>
              <td>{p.kind_display}</td>
              <td>{p.status_display}</td>
              <td>{p.created_at.slice(0, 10)}</td>
            </tr>
          ))}
          {data!.results.length === 0 && (
            <tr>
              <td colSpan={5}>Ingen pluklister.</td>
            </tr>
          )}
        </tbody>
      </table>
    </>
  );
}
