import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useNavigate } from "react-router-dom";
import { api } from "../../api/client";
import type {
  Asset,
  AssetType,
  Container,
  Paginated,
  PickList,
} from "../../api/types";
import { ErrorView } from "../../components/ui";

type Mode = "container" | "loan" | "adhoc";

interface AdhocLine {
  key: string;
  label: string;
  asset_type?: number;
  asset?: number;
  container?: number;
  quantity: number;
}

export function PickListCreate() {
  const navigate = useNavigate();
  const qc = useQueryClient();
  const [mode, setMode] = useState<Mode>("container");
  const [containerId, setContainerId] = useState("");
  const [loanId, setLoanId] = useState("");
  const [title, setTitle] = useState("");
  const [term, setTerm] = useState("");
  const [lines, setLines] = useState<AdhocLine[]>([]);

  const containers = useQuery({
    queryKey: ["containers"],
    queryFn: () => api<Paginated<Container>>("/containers/"),
  });
  const loans = useQuery({
    queryKey: ["loans"],
    queryFn: () => api<Paginated<{ id: number; code: string }>>("/loans/"),
  });
  const typeHits = useQuery({
    queryKey: ["pl-types", term],
    queryFn: () => api<Paginated<AssetType>>("/asset-types/", { params: { search: term } }),
    enabled: mode === "adhoc" && term.trim().length >= 2,
  });
  const assetHits = useQuery({
    queryKey: ["pl-assets", term],
    queryFn: () => api<Paginated<Asset>>("/assets/", { params: { search: term } }),
    enabled: mode === "adhoc" && term.trim().length >= 2,
  });

  const create = useMutation({
    mutationFn: () => {
      if (mode === "container") return api<PickList>("/pick-lists/", { method: "POST", body: { from_container: Number(containerId) } });
      if (mode === "loan") return api<PickList>("/pick-lists/", { method: "POST", body: { from_loan: Number(loanId) } });
      return api<PickList>("/pick-lists/", {
        method: "POST",
        body: {
          kind: "adhoc",
          title: title || "Ad hoc plukliste",
          lines: lines.map((l) => ({
            asset_type: l.asset_type ?? null,
            asset: l.asset ?? null,
            container: l.container ?? null,
            quantity: l.quantity,
          })),
        },
      });
    },
    onSuccess: (pl) => {
      qc.invalidateQueries({ queryKey: ["pick-lists"] });
      navigate(`/picklists/${pl.id}`);
    },
  });

  function addType(t: AssetType) {
    const key = `t${t.id}`;
    if (lines.some((l) => l.key === key)) return;
    setLines([...lines, { key, label: t.name, asset_type: t.id, quantity: 1 }]);
  }
  function addAsset(a: Asset) {
    const key = `a${a.id}`;
    if (lines.some((l) => l.key === key)) return;
    setLines([...lines, { key, label: a.asset_tag, asset: a.id, quantity: 1 }]);
  }

  const canSubmit =
    (mode === "container" && containerId) ||
    (mode === "loan" && loanId) ||
    (mode === "adhoc" && lines.length > 0);

  return (
    <>
      <p>
        <Link to="/picklists">&larr; Pluklister</Link>
      </p>
      <h1>Ny plukliste</h1>

      <label>
        Kilde
        <select value={mode} onChange={(e) => setMode(e.target.value as Mode)}>
          <option value="container">Fra kasse (pakkeliste)</option>
          <option value="loan">Fra udlejning</option>
          <option value="adhoc">Ad hoc</option>
        </select>
      </label>

      {mode === "container" && (
        <label>
          Kasse
          <select value={containerId} onChange={(e) => setContainerId(e.target.value)}>
            <option value="">– vælg –</option>
            {containers.data?.results.map((c) => (
              <option key={c.id} value={c.id}>
                {c.code} – {c.name}
              </option>
            ))}
          </select>
        </label>
      )}

      {mode === "loan" && (
        <label>
          Udlejning
          <select value={loanId} onChange={(e) => setLoanId(e.target.value)}>
            <option value="">– vælg –</option>
            {loans.data?.results.map((l) => (
              <option key={l.id} value={l.id}>
                {l.code}
              </option>
            ))}
          </select>
        </label>
      )}

      {mode === "adhoc" && (
        <>
          <label>
            Titel
            <input value={title} onChange={(e) => setTitle(e.target.value)} />
          </label>
          {lines.length > 0 && (
            <table>
              <tbody>
                {lines.map((l) => (
                  <tr key={l.key}>
                    <td>{l.label}</td>
                    <td>
                      <input
                        type="number"
                        min={1}
                        value={l.quantity}
                        style={{ width: "5rem" }}
                        onChange={(e) =>
                          setLines(lines.map((x) => (x.key === l.key ? { ...x, quantity: Number(e.target.value) } : x)))
                        }
                      />
                    </td>
                    <td>
                      <a href="#" onClick={(e) => { e.preventDefault(); setLines(lines.filter((x) => x.key !== l.key)); }}>
                        fjern
                      </a>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
          <input
            type="search"
            placeholder="Søg type eller enhed…"
            value={term}
            onChange={(e) => setTerm(e.target.value)}
          />
          {term.trim().length >= 2 && (
            <table>
              <tbody>
                {typeHits.data?.results.map((t) => (
                  <tr key={`t${t.id}`}>
                    <td>Type: {t.name}</td>
                    <td>
                      <button className="secondary outline" onClick={() => addType(t)}>Tilføj</button>
                    </td>
                  </tr>
                ))}
                {assetHits.data?.results.map((a) => (
                  <tr key={`a${a.id}`}>
                    <td>Enhed: {a.asset_tag}</td>
                    <td>
                      <button className="secondary outline" onClick={() => addAsset(a)}>Tilføj</button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </>
      )}

      {create.error && <ErrorView error={create.error} />}
      <button onClick={() => create.mutate()} aria-busy={create.isPending} disabled={!canSubmit}>
        Opret plukliste
      </button>
    </>
  );
}
