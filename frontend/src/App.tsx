import { Routes, Route } from "react-router-dom";
import { useAuth } from "./auth/AuthContext";
import { Login } from "./auth/Login";
import { Layout } from "./components/Layout";
import { Dashboard } from "./features/Dashboard";
import { Loading, Placeholder } from "./components/ui";

export function App() {
  const { user, loading } = useAuth();

  if (loading)
    return (
      <main className="container">
        <Loading label="Indlæser…" />
      </main>
    );

  if (!user) return <Login />;

  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<Dashboard />} />
        <Route path="inventory" element={<Placeholder title="Lagerstatus" />} />
        <Route path="types/:id" element={<Placeholder title="Type" />} />
        <Route path="assets/:id" element={<Placeholder title="Enhed" />} />
        <Route path="containers" element={<Placeholder title="Kasser" />} />
        <Route path="containers/:id" element={<Placeholder title="Kasse" />} />
        <Route path="loans" element={<Placeholder title="Udlejninger" />} />
        <Route path="loans/:id" element={<Placeholder title="Udlejning" />} />
        <Route path="picklists" element={<Placeholder title="Pluklister" />} />
        <Route path="scan" element={<Placeholder title="Scan / opslag" />} />
        <Route path="*" element={<Placeholder title="Ikke fundet" />} />
      </Route>
    </Routes>
  );
}
