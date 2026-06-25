import { Routes, Route } from "react-router-dom";
import { useAuth } from "./auth/AuthContext";
import { Login } from "./auth/Login";
import { Layout } from "./components/Layout";
import { Dashboard } from "./features/Dashboard";
import { Inventory } from "./features/inventory/Inventory";
import { AllUnits } from "./features/inventory/AllUnits";
import { AssetTypeDetail } from "./features/inventory/AssetTypeDetail";
import { AssetDetail } from "./features/assets/AssetDetail";
import { Containers } from "./features/containers/Containers";
import { ContainerDetail } from "./features/containers/ContainerDetail";
import { Loans } from "./features/loans/Loans";
import { LoanCreate } from "./features/loans/LoanCreate";
import { LoanDetail } from "./features/loans/LoanDetail";
import { PickLists } from "./features/picklists/PickLists";
import { PickListCreate } from "./features/picklists/PickListCreate";
import { PickListDetail } from "./features/picklists/PickListDetail";
import { Scan } from "./features/scan/Scan";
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
        <Route path="inventory" element={<Inventory />} />
        <Route path="units" element={<AllUnits />} />
        <Route path="types/:id" element={<AssetTypeDetail />} />
        <Route path="assets/:id" element={<AssetDetail />} />
        <Route path="containers" element={<Containers />} />
        <Route path="containers/:id" element={<ContainerDetail />} />
        <Route path="loans" element={<Loans />} />
        <Route path="loans/new" element={<LoanCreate />} />
        <Route path="loans/:id" element={<LoanDetail />} />
        <Route path="picklists" element={<PickLists />} />
        <Route path="picklists/new" element={<PickListCreate />} />
        <Route path="picklists/:id" element={<PickListDetail />} />
        <Route path="scan" element={<Scan />} />
        <Route path="*" element={<Placeholder title="Ikke fundet" />} />
      </Route>
    </Routes>
  );
}
