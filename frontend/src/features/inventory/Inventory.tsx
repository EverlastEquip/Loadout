import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { api } from "../../api/client";
import type { AssetType, Category, Location, Paginated } from "../../api/types";
import { Loading, ErrorView } from "../../components/ui";

export function Inventory() {
  const [search, setSearch] = useState("");
  const [category, setCategory] = useState("");
  const [mode, setMode] = useState("");
  const [availability, setAvailability] = useState("");
  const [location, setLocation] = useState("");

  const categories = useQuery({
    queryKey: ["categories"],
    queryFn: () => api<Paginated<Category>>("/categories/"),
  });
  const locations = useQuery({
    queryKey: ["locations"],
    queryFn: () => api<Paginated<Location>>("/locations/"),
  });

  const params = {
    search,
    category,
    tracking_mode: mode,
    availability,
    location,
  };
  const { data, isLoading, error } = useQuery({
    queryKey: ["asset-types", params],
    queryFn: () => api<Paginated<AssetType>>("/asset-types/", { params }),
  });

  return (
    <>
      <div className="actions" style={{ justifyContent: "space-between" }}>
        <h1>Lager</h1>
        <Link to="/units" role="button" className="secondary">
          Alle enheder
        </Link>
      </div>

      <div className="grid">
        <input type="search" placeholder="Søg type…" value={search} onChange={(e) => setSearch(e.target.value)} />
        <select value={category} onChange={(e) => setCategory(e.target.value)}>
          <option value="">Alle kategorier</option>
          {categories.data?.results.map((c) => (
            <option key={c.id} value={c.id}>{c.name}</option>
          ))}
        </select>
        <select value={mode} onChange={(e) => setMode(e.target.value)}>
          <option value="">Alle typer</option>
          <option value="serialized">Per enhed</option>
          <option value="bulk">Bulk</option>
        </select>
        <select value={availability} onChange={(e) => setAvailability(e.target.value)}>
          <option value="">Alle</option>
          <option value="available">Har ledige</option>
          <option value="none">Ingen ledige</option>
        </select>
        <select value={location} onChange={(e) => setLocation(e.target.value)}>
          <option value="">Alle lokationer</option>
          {locations.data?.results.map((l) => (
            <option key={l.id} value={l.id}>{l.name}</option>
          ))}
        </select>
      </div>

      {isLoading ? (
        <Loading />
      ) : error ? (
        <ErrorView error={error} />
      ) : (
        <table>
          <thead>
            <tr>
              <th>Type</th>
              <th>Kategori</th>
              <th>Sporing</th>
              <th>Ledige / i alt</th>
            </tr>
          </thead>
          <tbody>
            {data!.results.map((t) => (
              <tr key={t.id}>
                <td><Link to={`/types/${t.id}`}>{t.name}</Link></td>
                <td>{t.category_name ?? "–"}</td>
                <td>{t.tracking_mode === "bulk" ? "Bulk" : "Per enhed"}</td>
                <td>
                  {t.tracking_mode === "bulk"
                    ? `${t.quantity_available} / ${t.quantity_total} stk.`
                    : `${t.available_count} / ${t.unit_count} enheder`}
                </td>
              </tr>
            ))}
            {data!.results.length === 0 && (
              <tr><td colSpan={4}>Ingen typer fundet.</td></tr>
            )}
          </tbody>
        </table>
      )}
    </>
  );
}
