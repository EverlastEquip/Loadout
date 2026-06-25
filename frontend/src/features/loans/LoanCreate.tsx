import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useNavigate } from "react-router-dom";
import { api } from "../../api/client";
import type { Asset, AssetType, Container, Customer, Loan, Paginated } from "../../api/types";
import { ErrorView } from "../../components/ui";
import { CustomerQuickAdd } from "./CustomerQuickAdd";

interface PendingLine {
  key: string;
  label: string;
  asset_type?: number;
  quantity?: number;
  asset?: number;
  container?: number;
}

export function LoanCreate() {
  const navigate = useNavigate();
  const qc = useQueryClient();
  const [kind, setKind] = useState<"internal" | "rental">("internal");
  const [customer, setCustomer] = useState("");
  const [jobReference, setJobReference] = useState("");
  const [dueAt, setDueAt] = useState("");
  const [term, setTerm] = useState("");
  const [qty, setQty] = useState<Record<number, number>>({});
  const [lines, setLines] = useState<PendingLine[]>([]);

  const customers = useQuery({
    queryKey: ["customers"],
    queryFn: () => api<Paginated<Customer>>("/customers/"),
  });
  const typeHits = useQuery({
    queryKey: ["loan-types", term],
    queryFn: () => api<Paginated<AssetType>>("/asset-types/", { params: { search: term } }),
    enabled: term.trim().length >= 2,
  });
  const assetHits = useQuery({
    queryKey: ["loan-assets", term],
    queryFn: () => api<Paginated<Asset>>("/assets/", { params: { search: term, status: "available" } }),
    enabled: term.trim().length >= 2,
  });
  const containerHits = useQuery({
    queryKey: ["loan-containers", term],
    queryFn: () => api<Paginated<Container>>("/containers/", { params: { search: term, status: "available" } }),
    enabled: term.trim().length >= 2,
  });

  const create = useMutation({
    mutationFn: () =>
      api<Loan>("/loans/", {
        method: "POST",
        body: {
          kind,
          customer: kind === "rental" && customer ? Number(customer) : null,
          job_reference: kind === "internal" ? jobReference : "",
          due_at: dueAt ? new Date(dueAt).toISOString() : null,
          lines: lines.map((l) => ({
            asset_type: l.asset_type ?? null,
            quantity: l.quantity ?? 1,
            asset: l.asset ?? null,
            container: l.container ?? null,
          })),
        },
      }),
    onSuccess: (loan) => {
      qc.invalidateQueries({ queryKey: ["loans"] });
      navigate(`/loans/${loan.id}`);
    },
  });

  const add = (line: PendingLine) => {
    if (lines.some((l) => l.key === line.key)) return;
    setLines([...lines, line]);
  };

  return (
    <>
      <p><Link to="/loans">&larr; Udlejninger</Link></p>
      <h1>Ny udlejning</h1>

      <fieldset>
        <label>
          Art
          <select value={kind} onChange={(e) => setKind(e.target.value as "internal" | "rental")}>
            <option value="internal">Internt job</option>
            <option value="rental">Udlejning (kunde)</option>
          </select>
        </label>
        {kind === "rental" ? (
          <label>
            Kunde
            <div className="actions">
              <select value={customer} onChange={(e) => setCustomer(e.target.value)}>
                <option value="">– vælg –</option>
                {customers.data?.results.map((c) => (
                  <option key={c.id} value={c.id}>{c.name}</option>
                ))}
              </select>
              <CustomerQuickAdd
                onCreated={(c) => {
                  qc.invalidateQueries({ queryKey: ["customers"] });
                  setCustomer(String(c.id));
                }}
              />
            </div>
          </label>
        ) : (
          <label>
            Jobreference
            <input value={jobReference} onChange={(e) => setJobReference(e.target.value)} />
          </label>
        )}
        <label>
          Forventet retur
          <input type="datetime-local" value={dueAt} onChange={(e) => setDueAt(e.target.value)} />
        </label>
      </fieldset>

      <h2>Emner</h2>
      {lines.length > 0 ? (
        <ul>
          {lines.map((l) => (
            <li key={l.key}>
              {l.label}{" "}
              <a href="#" onClick={(e) => { e.preventDefault(); setLines(lines.filter((x) => x.key !== l.key)); }}>
                fjern
              </a>
            </li>
          ))}
        </ul>
      ) : (
        <p>Ingen emner tilføjet endnu.</p>
      )}

      <input type="search" placeholder="Søg type, enhed eller kasse…" value={term} onChange={(e) => setTerm(e.target.value)} />
      {term.trim().length >= 2 && (
        <table>
          <tbody>
            {typeHits.data?.results.map((t) => (
              <tr key={`t${t.id}`}>
                <td>Type: {t.name} {t.tracking_mode === "bulk" ? "(bulk)" : "(per enhed)"}</td>
                <td>
                  <input type="number" min={1} value={qty[t.id] ?? 1} style={{ width: "5rem" }}
                    onChange={(e) => setQty({ ...qty, [t.id]: Number(e.target.value) })} />
                </td>
                <td>
                  <button className="secondary outline" onClick={() =>
                    add({ key: `t${t.id}`, label: `${qty[t.id] ?? 1}× ${t.name}`, asset_type: t.id, quantity: qty[t.id] ?? 1 })}>
                    Tilføj
                  </button>
                </td>
              </tr>
            ))}
            {assetHits.data?.results.map((a) => (
              <tr key={`a${a.id}`}>
                <td>Enhed: {a.number} – {a.asset_type_name}</td>
                <td></td>
                <td>
                  <button className="secondary outline" onClick={() =>
                    add({ key: `a${a.id}`, label: `Enhed ${a.number}`, asset: a.id })}>Tilføj</button>
                </td>
              </tr>
            ))}
            {containerHits.data?.results.map((c) => (
              <tr key={`c${c.id}`}>
                <td>Kasse: {c.number} – {c.name}</td>
                <td></td>
                <td>
                  <button className="secondary outline" onClick={() =>
                    add({ key: `c${c.id}`, label: `Kasse ${c.number}`, container: c.id })}>Tilføj</button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}

      {create.error && <ErrorView error={create.error} />}
      <button onClick={() => create.mutate()} aria-busy={create.isPending} disabled={lines.length === 0}>
        Opret udlejning
      </button>
    </>
  );
}
