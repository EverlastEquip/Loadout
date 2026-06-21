import { useQuery } from "@tanstack/react-query";
import { Link, useParams } from "react-router-dom";
import { api } from "../../api/client";
import type { Asset, AssetType, Paginated } from "../../api/types";
import { Loading, ErrorView, StatusBadge } from "../../components/ui";

export function AssetTypeDetail() {
  const { id } = useParams();
  const type = useQuery({
    queryKey: ["asset-type", id],
    queryFn: () => api<AssetType>(`/asset-types/${id}/`),
  });
  const units = useQuery({
    queryKey: ["assets", { asset_type: id }],
    queryFn: () =>
      api<Paginated<Asset>>("/assets/", { params: { asset_type: id, ordering: "asset_tag" } }),
  });

  if (type.isLoading || units.isLoading) return <Loading />;
  if (type.error) return <ErrorView error={type.error} />;
  if (units.error) return <ErrorView error={units.error} />;

  const t = type.data!;
  return (
    <>
      <p>
        <Link to="/inventory">&larr; Lagerstatus</Link>
      </p>
      <h1>{t.name}</h1>
      <p>
        I alt <strong>{t.unit_count}</strong> · Ledige <strong>{t.available_count}</strong> ·
        Udlejet <strong>{t.on_loan_count}</strong> · Defekte <strong>{t.faulty_count}</strong>
      </p>

      <h2>Enheder</h2>
      <table>
        <thead>
          <tr>
            <th>Enhedskode</th>
            <th>Status</th>
            <th>Placering</th>
          </tr>
        </thead>
        <tbody>
          {units.data!.results.map((a) => (
            <tr key={a.id}>
              <td>
                <Link to={`/assets/${a.id}`}>{a.asset_tag}</Link>
              </td>
              <td>
                <StatusBadge status={a.status} label={a.status_display} />
              </td>
              <td>{a.effective_location_name ?? "–"}</td>
            </tr>
          ))}
        </tbody>
      </table>
      {units.data!.count > units.data!.results.length && (
        <p>
          <small>Viser {units.data!.results.length} af {units.data!.count}.</small>
        </p>
      )}
    </>
  );
}
