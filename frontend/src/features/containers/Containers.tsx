import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { api } from "../../api/client";
import type { Container, Paginated } from "../../api/types";
import { Loading, ErrorView, StatusBadge } from "../../components/ui";

export function Containers() {
  const { data, isLoading, error } = useQuery({
    queryKey: ["containers"],
    queryFn: () => api<Paginated<Container>>("/containers/"),
  });

  if (isLoading) return <Loading />;
  if (error) return <ErrorView error={error} />;

  return (
    <>
      <h1>Kasser</h1>
      <table>
        <thead>
          <tr>
            <th>Kode</th>
            <th>Navn</th>
            <th>Type</th>
            <th>Status</th>
            <th>Indhold</th>
          </tr>
        </thead>
        <tbody>
          {data!.results.map((c) => (
            <tr key={c.id}>
              <td>
                <Link to={`/containers/${c.id}`}>{c.code}</Link>
              </td>
              <td>{c.name}</td>
              <td>{c.kind_display}</td>
              <td>
                <StatusBadge status={c.status} label={c.status_display} />
              </td>
              <td>{c.item_count}</td>
            </tr>
          ))}
          {data!.results.length === 0 && (
            <tr>
              <td colSpan={5}>Ingen kasser.</td>
            </tr>
          )}
        </tbody>
      </table>
    </>
  );
}
