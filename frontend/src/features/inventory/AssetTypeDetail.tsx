import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useParams } from "react-router-dom";
import { api } from "../../api/client";
import type { Asset, AssetTypeDetail as TypeDetail, Paginated } from "../../api/types";
import { Loading, ErrorView, StatusBadge } from "../../components/ui";

export function AssetTypeDetail() {
  const { id } = useParams();
  const type = useQuery({
    queryKey: ["asset-type", id],
    queryFn: () => api<TypeDetail>(`/asset-types/${id}/`),
  });

  if (type.isLoading) return <Loading />;
  if (type.error) return <ErrorView error={type.error} />;
  const t = type.data!;

  return (
    <>
      <p><Link to="/inventory">&larr; Lager</Link></p>
      <hgroup>
        <h1>{t.name}</h1>
        <p>{t.tracking_mode === "bulk" ? "Bulk-type" : "Per enhed"}{t.category_name ? ` · ${t.category_name}` : ""}</p>
      </hgroup>
      {t.tracking_mode === "bulk" ? <BulkStock type={t} /> : <SerializedUnits typeId={id!} type={t} />}
    </>
  );
}

function SerializedUnits({ typeId, type }: { typeId: string; type: TypeDetail }) {
  const [status, setStatus] = useState("");
  const units = useQuery({
    queryKey: ["assets", { asset_type: typeId, status }],
    queryFn: () =>
      api<Paginated<Asset>>("/assets/", {
        params: { asset_type: typeId, status, ordering: "number" },
      }),
  });

  return (
    <>
      <p>
        I alt <strong>{type.unit_count}</strong> · Ledige <strong>{type.available_count}</strong> ·
        Udlejet <strong>{type.on_loan_count}</strong> · Defekte <strong>{type.faulty_count}</strong>
      </p>

      <h2>Enheder</h2>
      <select value={status} onChange={(e) => setStatus(e.target.value)}>
        <option value="">Alle statusser</option>
        <option value="available">Tilgængelig</option>
        <option value="on_loan">Udlejet</option>
        <option value="faulty">Defekt</option>
        <option value="in_service">På service</option>
        <option value="retired">Kasseret</option>
      </select>
      {units.isLoading ? (
        <Loading />
      ) : (
        <table>
          <thead>
            <tr><th>Stregkode</th><th>Status</th><th>Placering</th></tr>
          </thead>
          <tbody>
            {units.data!.results.map((a) => (
              <tr key={a.id}>
                <td><Link to={`/assets/${a.id}`}>{a.number}</Link></td>
                <td><StatusBadge status={a.status} label={a.status_display} /></td>
                <td>{a.effective_location_name ?? "–"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {units.data && units.data.count > units.data.results.length && (
        <p><small>Viser {units.data.results.length} af {units.data.count}.</small></p>
      )}
    </>
  );
}

function BulkStock({ type }: { type: TypeDetail }) {
  const qc = useQueryClient();
  const [delta, setDelta] = useState("");
  const [reason, setReason] = useState("buy_in");
  const [note, setNote] = useState("");

  const adjust = useMutation({
    mutationFn: () =>
      api(`/asset-types/${type.id}/adjust-stock/`, {
        method: "POST",
        body: { delta: Number(delta), reason, note },
      }),
    onSuccess: () => {
      setDelta("");
      setNote("");
      qc.invalidateQueries({ queryKey: ["asset-type", String(type.id)] });
    },
  });

  return (
    <>
      <article>
        <div className="grid">
          <div><h2>{type.quantity_available}</h2><p>Ledige</p></div>
          <div><h2>{type.quantity_total}</h2><p>I alt</p></div>
          <div><h2>{type.quantity_on_loan}</h2><p>Udlejet</p></div>
        </div>
        <p>Bin-stregkode: <strong>{type.number}</strong>{" "}
          <a href={`/api/asset-types/${type.id}/bin-label/`} target="_blank" rel="noreferrer">label (PDF)</a>
        </p>
      </article>

      {type.custom_values.length > 0 && (
        <article>
          <h3>Felter</h3>
          <dl>
            {type.custom_values.map((v) => (
              <div key={v.definition}><dt>{v.definition_name}</dt><dd>{v.value}</dd></div>
            ))}
          </dl>
        </article>
      )}

      <h2>Reguler lager</h2>
      <div className="grid">
        <input type="number" placeholder="Ændring (+/−)" value={delta} onChange={(e) => setDelta(e.target.value)} />
        <select value={reason} onChange={(e) => setReason(e.target.value)}>
          <option value="buy_in">Indkøb</option>
          <option value="scrap">Kassering</option>
          <option value="correction">Korrektion</option>
        </select>
        <input placeholder="Note" value={note} onChange={(e) => setNote(e.target.value)} />
        <button onClick={() => adjust.mutate()} aria-busy={adjust.isPending} disabled={!delta}>
          Reguler
        </button>
      </div>
      {adjust.error && <ErrorView error={adjust.error} />}

      <h2>Lagerhistorik</h2>
      {type.stock_adjustments.length > 0 ? (
        <table>
          <thead><tr><th>Dato</th><th>Ændring</th><th>Årsag</th><th>Antal efter</th><th>Note</th></tr></thead>
          <tbody>
            {type.stock_adjustments.map((s) => (
              <tr key={s.id}>
                <td>{s.created_at.slice(0, 10)}</td>
                <td>{s.delta > 0 ? `+${s.delta}` : s.delta}</td>
                <td>{s.reason_display}</td>
                <td>{s.quantity_after}</td>
                <td>{s.note}</td>
              </tr>
            ))}
          </tbody>
        </table>
      ) : (
        <p>Ingen reguleringer endnu.</p>
      )}
    </>
  );
}
