import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { api, ApiError } from "../../api/client";
import type { ResolveResult } from "../../api/types";

// Map a resolved entity type to its SPA route.
const ROUTE: Record<string, (id: number) => string> = {
  asset: (id) => `/assets/${id}`,
  container: (id) => `/containers/${id}`,
  loan: (id) => `/loans/${id}`,
  picklist: (id) => `/picklists/${id}`,
};

export function Scan() {
  const navigate = useNavigate();
  const [code, setCode] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setBusy(true);
    try {
      const result = await api<ResolveResult>(`/resolve/${encodeURIComponent(code.trim())}/`);
      const route = ROUTE[result.type];
      if (route) navigate(route(result.id));
      else setError(`Ukendt type: ${result.type}`);
    } catch (err) {
      setError(err instanceof ApiError && err.status === 404 ? "Ukendt kode." : "Der opstod en fejl.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <h1>Scan / opslag</h1>
      <p>Indtast eller scan en kode (fx AST-000123, CASE-0042, LOAN-2026-0001).</p>
      <form onSubmit={onSubmit}>
        <input
          type="search"
          name="code"
          placeholder="Kode…"
          value={code}
          onChange={(e) => setCode(e.target.value)}
          // Most QR/barcode scanners type the code and send Enter.
          autoFocus
          autoComplete="off"
        />
        {error && <p style={{ color: "var(--pico-del-color)" }}>{error}</p>}
        <button type="submit" aria-busy={busy} disabled={!code.trim()}>
          Slå op
        </button>
      </form>
    </>
  );
}
