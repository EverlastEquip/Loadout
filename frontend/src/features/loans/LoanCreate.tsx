import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useNavigate } from "react-router-dom";
import { api } from "../../api/client";
import type { Asset, Container, Customer, Loan, Paginated } from "../../api/types";
import { ErrorView } from "../../components/ui";

interface PendingLine {
  key: string;
  label: string;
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
  const [lines, setLines] = useState<PendingLine[]>([]);

  const customers = useQuery({
    queryKey: ["customers"],
    queryFn: () => api<Paginated<Customer>>("/customers/"),
  });
  const assetHits = useQuery({
    queryKey: ["loan-assets", term],
    queryFn: () =>
      api<Paginated<Asset>>("/assets/", { params: { search: term, status: "available" } }),
    enabled: term.trim().length >= 2,
  });
  const containerHits = useQuery({
    queryKey: ["loan-containers", term],
    queryFn: () =>
      api<Paginated<Container>>("/containers/", { params: { search: term, status: "available" } }),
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
          lines: lines.map((l) => ({ asset: l.asset ?? null, container: l.container ?? null })),
        },
      }),
    onSuccess: (loan) => {
      qc.invalidateQueries({ queryKey: ["loans"] });
      navigate(`/loans/${loan.id}`);
    },
  });

  function addAsset(a: Asset) {
    const key = `a${a.id}`;
    if (lines.some((l) => l.key === key)) return;
    setLines([...lines, { key, label: `${a.asset_tag} – ${a.asset_type_name}`, asset: a.id }]);
  }
  function addContainer(c: Container) {
    const key = `c${c.id}`;
    if (lines.some((l) => l.key === key)) return;
    setLines([...lines, { key, label: `Kasse ${c.code} – ${c.name}`, container: c.id }]);
  }

  return (
    <>
      <p>
        <Link to="/loans">&larr; Udlejninger</Link>
      </p>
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
            <select value={customer} onChange={(e) => setCustomer(e.target.value)}>
              <option value="">– vælg –</option>
              {customers.data?.results.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
            </select>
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
              <a
                href="#"
                onClick={(e) => {
                  e.preventDefault();
                  setLines(lines.filter((x) => x.key !== l.key));
                }}
              >
                fjern
              </a>
            </li>
          ))}
        </ul>
      ) : (
        <p>Ingen emner tilføjet endnu.</p>
      )}

      <input
        type="search"
        placeholder="Søg enhed eller kasse (kode/navn)…"
        value={term}
        onChange={(e) => setTerm(e.target.value)}
      />
      {(assetHits.data || containerHits.data) && term.trim().length >= 2 && (
        <table>
          <tbody>
            {assetHits.data?.results.map((a) => (
              <tr key={`a${a.id}`}>
                <td>{a.asset_tag}</td>
                <td>{a.asset_type_name}</td>
                <td>
                  <button className="secondary outline" onClick={() => addAsset(a)}>
                    Tilføj
                  </button>
                </td>
              </tr>
            ))}
            {containerHits.data?.results.map((c) => (
              <tr key={`c${c.id}`}>
                <td>Kasse {c.code}</td>
                <td>{c.name}</td>
                <td>
                  <button className="secondary outline" onClick={() => addContainer(c)}>
                    Tilføj
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}

      {create.error && <ErrorView error={create.error} />}
      <button
        onClick={() => create.mutate()}
        aria-busy={create.isPending}
        disabled={lines.length === 0}
      >
        Opret udlejning
      </button>
    </>
  );
}
