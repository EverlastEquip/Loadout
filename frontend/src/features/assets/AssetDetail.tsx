import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useNavigate, useParams } from "react-router-dom";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { api, apiUpload } from "../../api/client";
import type { Asset, FaultReport, HistoryItem, Paginated, ServiceRecord } from "../../api/types";
import { Loading, ErrorView, StatusBadge } from "../../components/ui";
import { Dialog } from "../../components/Dialog";

const faultSchema = z.object({
  description: z.string().min(1, "Påkrævet"),
  severity: z.enum(["low", "medium", "high"]),
});
type FaultForm = z.infer<typeof faultSchema>;

const serviceSchema = z.object({
  date: z.string().min(1, "Påkrævet"),
  record_type: z.enum(["inspection", "repair", "maintenance"]),
  description: z.string().min(1, "Påkrævet"),
  performed_by: z.string().min(1, "Påkrævet"),
});
type ServiceForm = z.infer<typeof serviceSchema>;

export function AssetDetail() {
  const { id } = useParams();
  const navigate = useNavigate();
  const qc = useQueryClient();
  const [faultOpen, setFaultOpen] = useState(false);
  const [serviceOpen, setServiceOpen] = useState(false);

  const asset = useQuery({ queryKey: ["asset", id], queryFn: () => api<Asset>(`/assets/${id}/`) });
  const history = useQuery({
    queryKey: ["asset-history", id],
    queryFn: () => api<HistoryItem[]>(`/assets/${id}/history/`),
  });

  const clone = useMutation({
    mutationFn: () => api<Asset>(`/assets/${id}/clone/`, { method: "POST" }),
    onSuccess: (a) => navigate(`/assets/${a.id}`),
  });
  const uploadImage = useMutation({
    mutationFn: (file: File) => {
      const fd = new FormData();
      fd.append("image", file);
      return apiUpload(`/assets/${id}/images/`, fd);
    },
    onSuccess: () => qc.invalidateQueries({ queryKey: ["asset", id] }),
  });
  const uploadAttachment = useMutation({
    mutationFn: (file: File) => {
      const fd = new FormData();
      fd.append("file", file);
      return apiUpload(`/assets/${id}/attachments/`, fd);
    },
    onSuccess: () => qc.invalidateQueries({ queryKey: ["asset", id] }),
  });
  const faults = useQuery({
    queryKey: ["fault-reports", { asset: id }],
    queryFn: () => api<Paginated<FaultReport>>("/fault-reports/", { params: { asset: id } }),
  });
  const services = useQuery({
    queryKey: ["service-records", { asset: id }],
    queryFn: () => api<Paginated<ServiceRecord>>("/service-records/", { params: { asset: id } }),
  });

  function invalidate() {
    qc.invalidateQueries({ queryKey: ["asset", id] });
    qc.invalidateQueries({ queryKey: ["fault-reports", { asset: id }] });
    qc.invalidateQueries({ queryKey: ["service-records", { asset: id }] });
  }

  const faultForm = useForm<FaultForm>({
    resolver: zodResolver(faultSchema),
    defaultValues: { severity: "medium", description: "" },
  });
  const reportFault = useMutation({
    mutationFn: (body: FaultForm) =>
      api(`/assets/${id}/report-fault/`, { method: "POST", body }),
    onSuccess: () => {
      setFaultOpen(false);
      faultForm.reset();
      invalidate();
    },
  });

  const serviceForm = useForm<ServiceForm>({
    resolver: zodResolver(serviceSchema),
    defaultValues: { record_type: "repair", date: new Date().toISOString().slice(0, 10) },
  });
  const logService = useMutation({
    mutationFn: (body: ServiceForm) =>
      api(`/assets/${id}/log-service/`, { method: "POST", body }),
    onSuccess: () => {
      setServiceOpen(false);
      serviceForm.reset();
      invalidate();
    },
  });

  const resolveFault = useMutation({
    mutationFn: (faultId: number) =>
      api(`/fault-reports/${faultId}/resolve/`, { method: "POST", body: { return_to: "available" } }),
    onSuccess: invalidate,
  });

  if (asset.isLoading) return <Loading />;
  if (asset.error) return <ErrorView error={asset.error} />;
  const a = asset.data!;

  return (
    <>
      <p>
        <Link to={`/types/${a.asset_type}`}>&larr; {a.asset_type_name}</Link>
      </p>
      <hgroup>
        <h1>{a.asset_tag}</h1>
        <p>
          <StatusBadge status={a.status} label={a.status_display} /> · {a.asset_type_name}
        </p>
      </hgroup>

      <div className="actions">
        <button onClick={() => setFaultOpen(true)}>Fejlmeld</button>
        <button className="secondary" onClick={() => setServiceOpen(true)}>
          Log service
        </button>
        <button className="secondary outline" onClick={() => clone.mutate()} aria-busy={clone.isPending}>
          Klon enhed
        </button>
        <a role="button" className="secondary outline" href={`/api/assets/${a.id}/label/`} target="_blank" rel="noreferrer">
          Stregkode-label (PDF)
        </a>
      </div>

      <article>
        <dl>
          <dt>Placering</dt>
          <dd>
            {a.container ? (
              <Link to={`/containers/${a.container}`}>I kasse</Link>
            ) : (
              (a.effective_location_name ?? "–")
            )}
          </dd>
          {a.serial_number && (<><dt>Serienummer</dt><dd>{a.serial_number}</dd></>)}
          {a.supplier && (<><dt>Leverandør</dt><dd>{a.supplier}</dd></>)}
          {a.purchase_date && (<><dt>Købsdato</dt><dd>{a.purchase_date}</dd></>)}
          {a.purchase_price && (<><dt>Købspris</dt><dd>{a.purchase_price}</dd></>)}
          {a.warranty_until && (<><dt>Garanti til</dt><dd>{a.warranty_until}</dd></>)}
          {a.notes && (<><dt>Noter</dt><dd>{a.notes}</dd></>)}
        </dl>
        {a.custom_values.length > 0 && (
          <dl>
            {a.custom_values.map((v) => (
              <div key={v.definition}>
                <dt>{v.definition_name}</dt>
                <dd>{v.value}</dd>
              </div>
            ))}
          </dl>
        )}
      </article>

      <h2>Billeder</h2>
      <div className="actions">
        {a.images.map((img) => (
          <a key={img.id} href={img.image} target="_blank" rel="noreferrer">
            <img src={img.image} alt={img.caption} style={{ height: "80px", borderRadius: "4px" }} />
          </a>
        ))}
        {a.images.length === 0 && <small>Ingen billeder.</small>}
      </div>
      <input type="file" accept="image/*"
        onChange={(e) => e.target.files?.[0] && uploadImage.mutate(e.target.files[0])} />

      <h2>Bilag</h2>
      <ul>
        {a.attachments.map((f) => (
          <li key={f.id}><a href={f.file} target="_blank" rel="noreferrer">{f.name}</a></li>
        ))}
        {a.attachments.length === 0 && <li><small>Ingen bilag.</small></li>}
      </ul>
      <input type="file"
        onChange={(e) => e.target.files?.[0] && uploadAttachment.mutate(e.target.files[0])} />

      <h2>Historik</h2>
      {history.data && history.data.length > 0 ? (
        <table>
          <thead><tr><th>Tidspunkt</th><th>Hændelse</th><th>Beskrivelse</th></tr></thead>
          <tbody>
            {history.data.map((h, i) => (
              <tr key={i}>
                <td>{h.timestamp.slice(0, 16).replace("T", " ")}</td>
                <td>{h.type}</td>
                <td>{h.description}</td>
              </tr>
            ))}
          </tbody>
        </table>
      ) : (
        <p>Ingen historik.</p>
      )}

      <h2>Fejlmeldinger</h2>
      {faults.data && faults.data.results.length > 0 ? (
        <table>
          <thead>
            <tr>
              <th>Meldt</th>
              <th>Alvor</th>
              <th>Beskrivelse</th>
              <th>Status</th>
              <th></th>
            </tr>
          </thead>
          <tbody>
            {faults.data.results.map((f) => (
              <tr key={f.id}>
                <td>{f.reported_at.slice(0, 10)}</td>
                <td>{f.severity_display}</td>
                <td>{f.description}</td>
                <td>{f.status_display}</td>
                <td>
                  {f.status !== "resolved" && (
                    <button
                      className="secondary outline"
                      onClick={() => resolveFault.mutate(f.id)}
                    >
                      Løs
                    </button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      ) : (
        <p>Ingen fejlmeldinger.</p>
      )}

      <h2>Servicehistorik</h2>
      {services.data && services.data.results.length > 0 ? (
        <table>
          <thead>
            <tr>
              <th>Dato</th>
              <th>Art</th>
              <th>Beskrivelse</th>
              <th>Udført af</th>
            </tr>
          </thead>
          <tbody>
            {services.data.results.map((s) => (
              <tr key={s.id}>
                <td>{s.date}</td>
                <td>{s.record_type_display}</td>
                <td>{s.description}</td>
                <td>{s.performed_by}</td>
              </tr>
            ))}
          </tbody>
        </table>
      ) : (
        <p>Ingen serviceposter.</p>
      )}

      <Dialog open={faultOpen} onClose={() => setFaultOpen(false)} title="Fejlmeld enhed">
        <form onSubmit={faultForm.handleSubmit((v) => reportFault.mutate(v))}>
          <label>
            Beskrivelse
            <textarea {...faultForm.register("description")} rows={3} />
          </label>
          <label>
            Alvorlighed
            <select {...faultForm.register("severity")}>
              <option value="low">Lav</option>
              <option value="medium">Mellem</option>
              <option value="high">Høj</option>
            </select>
          </label>
          {reportFault.error && <ErrorView error={reportFault.error} />}
          <button type="submit" aria-busy={reportFault.isPending}>
            Fejlmeld
          </button>
        </form>
      </Dialog>

      <Dialog open={serviceOpen} onClose={() => setServiceOpen(false)} title="Log service">
        <form onSubmit={serviceForm.handleSubmit((v) => logService.mutate(v))}>
          <label>
            Dato
            <input type="date" {...serviceForm.register("date")} />
          </label>
          <label>
            Art
            <select {...serviceForm.register("record_type")}>
              <option value="inspection">Inspektion</option>
              <option value="repair">Reparation</option>
              <option value="maintenance">Vedligehold</option>
            </select>
          </label>
          <label>
            Beskrivelse
            <textarea {...serviceForm.register("description")} rows={3} />
          </label>
          <label>
            Udført af
            <input {...serviceForm.register("performed_by")} />
          </label>
          {logService.error && <ErrorView error={logService.error} />}
          <button type="submit" aria-busy={logService.isPending}>
            Gem servicepost
          </button>
        </form>
      </Dialog>
    </>
  );
}
