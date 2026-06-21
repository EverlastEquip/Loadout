import { useState, type FormEvent } from "react";
import { useAuth } from "./AuthContext";
import { ApiError } from "../api/client";

export function Login() {
  const { login } = useAuth();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setBusy(true);
    try {
      await login(username, password);
    } catch (err) {
      setError(
        err instanceof ApiError ? "Ugyldigt brugernavn eller adgangskode." : "Der opstod en fejl.",
      );
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="container" style={{ maxWidth: "24rem", marginTop: "10vh" }}>
      <hgroup>
        <h1>Loadout</h1>
        <p>Log ind for at fortsætte.</p>
      </hgroup>
      <form onSubmit={onSubmit}>
        <label>
          Brugernavn
          <input
            name="username"
            value={username}
            onChange={(e) => setUsername(e.target.value)}
            autoComplete="username"
            required
          />
        </label>
        <label>
          Adgangskode
          <input
            name="password"
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            autoComplete="current-password"
            required
          />
        </label>
        {error && <p style={{ color: "var(--pico-del-color)" }}>{error}</p>}
        <button type="submit" aria-busy={busy} disabled={busy}>
          Log ind
        </button>
      </form>
    </main>
  );
}
