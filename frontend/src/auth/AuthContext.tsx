import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import { api, ApiError } from "../api/client";
import type { User } from "../api/types";

interface AuthState {
  user: User | null;
  loading: boolean;
  login: (username: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthState | undefined>(undefined);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    // Hitting /me primes the CSRF cookie and tells us if we're logged in.
    api<User>("/auth/me/")
      .then(setUser)
      .catch((err) => {
        if (!(err instanceof ApiError && err.status === 403)) console.error(err);
      })
      .finally(() => setLoading(false));
  }, []);

  async function login(username: string, password: string) {
    const u = await api<User>("/auth/login/", {
      method: "POST",
      body: { username, password },
    });
    setUser(u);
  }

  async function logout() {
    await api("/auth/logout/", { method: "POST" });
    setUser(null);
  }

  return (
    <AuthContext.Provider value={{ user, loading, login, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within AuthProvider");
  return ctx;
}
