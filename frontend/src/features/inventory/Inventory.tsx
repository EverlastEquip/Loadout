import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { api } from "../../api/client";
import type { AssetType, Paginated } from "../../api/types";
import { Loading, ErrorView } from "../../components/ui";

export function Inventory() {
  const [search, setSearch] = useState("");
  const { data, isLoading, error } = useQuery({
    queryKey: ["asset-types", search],
    queryFn: () => api<Paginated<AssetType>>("/asset-types/", { params: { search } }),
  });

  if (isLoading) return <Loading />;
  if (error) return <ErrorView error={error} />;

  return (
    <>
      <h1>Lagerstatus</h1>
      <input
        type="search"
        placeholder="Søg type…"
        value={search}
        onChange={(e) => setSearch(e.target.value)}
      />
      <table>
        <thead>
          <tr>
            <th>Type</th>
            <th>Kategori</th>
            <th>I alt</th>
            <th>Ledige</th>
            <th>Udlejet</th>
            <th>Defekte</th>
          </tr>
        </thead>
        <tbody>
          {data!.results.map((t) => (
            <tr key={t.id}>
              <td>
                <Link to={`/types/${t.id}`}>{t.name}</Link>
              </td>
              <td>{t.category_name ?? "–"}</td>
              <td>{t.unit_count}</td>
              <td>{t.available_count}</td>
              <td>{t.on_loan_count}</td>
              <td>{t.faulty_count}</td>
            </tr>
          ))}
          {data!.results.length === 0 && (
            <tr>
              <td colSpan={6}>Ingen typer fundet.</td>
            </tr>
          )}
        </tbody>
      </table>
    </>
  );
}
