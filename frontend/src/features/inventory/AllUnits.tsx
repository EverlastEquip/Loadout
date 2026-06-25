import { useState } from "react";
import { useQuery, keepPreviousData } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { api } from "../../api/client";
import type { Asset, Location, Paginated } from "../../api/types";
import { Loading, ErrorView, StatusBadge } from "../../components/ui";

// Flat list of every serialized unit (the "long list"), paginated + filterable.
export function AllUnits() {
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState("");
  const [location, setLocation] = useState("");
  const [page, setPage] = useState(1);

  const locations = useQuery({
    queryKey: ["locations"],
    queryFn: () => api<Paginated<Location>>("/locations/"),
  });

  const params = { search, status, location, page, ordering: "number" };
  const { data, isLoading, error } = useQuery({
    queryKey: ["all-units", params],
    queryFn: () => api<Paginated<Asset>>("/assets/", { params }),
    placeholderData: keepPreviousData,
  });

  return (
    <>
      <div className="actions" style={{ justifyContent: "space-between" }}>
        <h1>Alle enheder</h1>
        <Link to="/inventory" role="button" className="secondary">Grupperet</Link>
      </div>

      <div className="grid">
        <input type="search" placeholder="Søg kode/serie/type…" value={search}
          onChange={(e) => { setPage(1); setSearch(e.target.value); }} />
        <select value={status} onChange={(e) => { setPage(1); setStatus(e.target.value); }}>
          <option value="">Alle statusser</option>
          <option value="available">Tilgængelig</option>
          <option value="on_loan">Udlejet</option>
          <option value="faulty">Defekt</option>
          <option value="in_service">På service</option>
          <option value="retired">Kasseret</option>
        </select>
        <select value={location} onChange={(e) => { setPage(1); setLocation(e.target.value); }}>
          <option value="">Alle lokationer</option>
          {locations.data?.results.map((l) => (<option key={l.id} value={l.id}>{l.name}</option>))}
        </select>
      </div>

      {isLoading ? <Loading /> : error ? <ErrorView error={error} /> : (
        <>
          <table>
            <thead>
              <tr><th>Stregkode</th><th>Type</th><th>Status</th><th>Placering</th></tr>
            </thead>
            <tbody>
              {data!.results.map((a) => (
                <tr key={a.id}>
                  <td><Link to={`/assets/${a.id}`}>{a.number}</Link></td>
                  <td>{a.asset_type_name}</td>
                  <td><StatusBadge status={a.status} label={a.status_display} /></td>
                  <td>{a.effective_location_name ?? "–"}</td>
                </tr>
              ))}
              {data!.results.length === 0 && <tr><td colSpan={4}>Ingen enheder.</td></tr>}
            </tbody>
          </table>
          <div className="actions">
            <button className="secondary" disabled={!data!.previous} onClick={() => setPage((p) => p - 1)}>Forrige</button>
            <span><small>{data!.count} enheder</small></span>
            <button className="secondary" disabled={!data!.next} onClick={() => setPage((p) => p + 1)}>Næste</button>
          </div>
        </>
      )}
    </>
  );
}
