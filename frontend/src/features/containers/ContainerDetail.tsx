import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useParams } from "react-router-dom";
import { api } from "../../api/client";
import type { Asset, Container, Paginated } from "../../api/types";
import { Loading, ErrorView, StatusBadge } from "../../components/ui";
import { StatusHeader } from "../../components/StatusHeader";

export function ContainerDetail() {
  const { id } = useParams();
  const qc = useQueryClient();
  const [term, setTerm] = useState("");
  const [edit, setEdit] = useState<{ name: string; kind: string } | null>(null);

  const container = useQuery({
    queryKey: ["container", id],
    queryFn: () => api<Container>(`/containers/${id}/`),
  });

  const candidates = useQuery({
    queryKey: ["assets-available", term],
    queryFn: () =>
      api<Paginated<Asset>>("/assets/", { params: { search: term, status: "available" } }),
    enabled: term.trim().length >= 2,
  });

  const refresh = () => {
    qc.invalidateQueries({ queryKey: ["container", id] });
    qc.invalidateQueries({ queryKey: ["assets-available"] });
  };

  const pack = useMutation({
    mutationFn: (asset_ids: number[]) =>
      api(`/containers/${id}/pack/`, { method: "POST", body: { asset_ids } }),
    onSuccess: () => {
      setTerm("");
      refresh();
    },
  });
  const unpack = useMutation({
    mutationFn: (asset_ids: number[]) =>
      api(`/containers/${id}/unpack/`, { method: "POST", body: { asset_ids } }),
    onSuccess: refresh,
  });
  const saveEdit = useMutation({
    mutationFn: (body: { name: string; kind: string }) =>
      api(`/containers/${id}/`, { method: "PATCH", body }),
    onSuccess: () => { setEdit(null); refresh(); },
  });

  if (container.isLoading) return <Loading />;
  if (container.error) return <ErrorView error={container.error} />;
  const c = container.data!;
  const pl = c.packlist;

  const actions = (
    <>
      <a role="button" className="secondary outline" href={`/api/containers/${c.id}/content-list/`} target="_blank" rel="noreferrer">
        Indholdsliste (PDF)
      </a>
      <a role="button" className="secondary outline" href={`/api/containers/${c.id}/label/`} target="_blank" rel="noreferrer">
        Label (PDF)
      </a>
      <button className="secondary outline" onClick={() => setEdit({ name: c.name, kind: c.kind })}>
        Rediger
      </button>
    </>
  );

  return (
    <>
      <p>
        <Link to="/containers">&larr; Kasser</Link>
      </p>
      <StatusHeader
        title={`${c.number} – ${c.name}`}
        status={c.status}
        statusLabel={`${c.status_display} · ${c.kind_display}`}
        facts={[
          { label: "Indhold", value: `${c.item_count} emne(r)` },
          { label: "Mangler", value: pl ? pl.missing_count : 0 },
        ]}
        actions={actions}
      />

      {edit && (
        <article>
          <h3>Rediger kasse</h3>
          <label>Navn<input value={edit.name} onChange={(e) => setEdit({ ...edit, name: e.target.value })} /></label>
          <label>
            Type
            <select value={edit.kind} onChange={(e) => setEdit({ ...edit, kind: e.target.value })}>
              <option value="case">Kasse</option>
              <option value="flightcase">Flightcase</option>
              <option value="box">Boks</option>
              <option value="other">Andet</option>
            </select>
          </label>
          <div className="actions">
            <button onClick={() => saveEdit.mutate(edit)} aria-busy={saveEdit.isPending}>Gem</button>
            <button className="secondary" onClick={() => setEdit(null)}>Annullér</button>
          </div>
        </article>
      )}

      {pl && (
        <article>
          <h2>Pakkestatus</h2>
          {pl.is_complete ? (
            <p>
              <strong>Komplet</strong> – alle forventede emner er i kassen.
            </p>
          ) : (
            <p style={{ color: "var(--pico-del-color)" }}>
              <strong>Mangler {pl.missing_count} emne(r).</strong>
            </p>
          )}
          {pl.lines.length > 0 && (
            <table>
              <thead>
                <tr>
                  <th>Forventet</th>
                  <th>Antal</th>
                  <th>Til stede</th>
                  <th>Mangler</th>
                </tr>
              </thead>
              <tbody>
                {pl.lines.map((line, i) => (
                  <tr key={i}>
                    <td>{line.label}</td>
                    <td>{line.expected}</td>
                    <td>{line.present}</td>
                    <td>{line.missing > 0 ? <strong>{line.missing}</strong> : 0}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </article>
      )}

      <h2>Indhold</h2>
      {c.contents && c.contents.length > 0 ? (
        <table>
          <thead>
            <tr>
              <th>Enhedskode</th>
              <th>Type</th>
              <th>Status</th>
              <th></th>
            </tr>
          </thead>
          <tbody>
            {c.contents.map((a) => (
              <tr key={a.id}>
                <td>
                  <Link to={`/assets/${a.id}`}>{a.asset_tag}</Link>
                </td>
                <td>{a.asset_type_name}</td>
                <td>
                  <StatusBadge status={a.status} label={a.status_display} />
                </td>
                <td>
                  <button className="secondary outline" onClick={() => unpack.mutate([a.id])}>
                    Tag ud
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      ) : (
        <p>Kassen er tom.</p>
      )}

      <h2>Pak enheder i kassen</h2>
      <input
        type="search"
        placeholder="Søg ledige enheder (kode/serie)…"
        value={term}
        onChange={(e) => setTerm(e.target.value)}
      />
      {candidates.data && candidates.data.results.length > 0 && (
        <table>
          <tbody>
            {candidates.data.results.map((a) => (
              <tr key={a.id}>
                <td>{a.asset_tag}</td>
                <td>{a.asset_type_name}</td>
                <td>
                  <button onClick={() => pack.mutate([a.id])} aria-busy={pack.isPending}>
                    Pak i kasse
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </>
  );
}
