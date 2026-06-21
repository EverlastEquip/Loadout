import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { api } from "../api/client";
import type { AssetType, Loan, Paginated } from "../api/types";
import { Loading, ErrorView } from "../components/ui";

export function Dashboard() {
  const types = useQuery({
    queryKey: ["asset-types"],
    queryFn: () => api<Paginated<AssetType>>("/asset-types/"),
  });
  const loans = useQuery({
    queryKey: ["loans"],
    queryFn: () => api<Paginated<Loan>>("/loans/"),
  });

  if (types.isLoading || loans.isLoading) return <Loading />;
  if (types.error) return <ErrorView error={types.error} />;
  if (loans.error) return <ErrorView error={loans.error} />;

  const allTypes = types.data!.results;
  const available = allTypes.reduce((n, t) => n + t.available_count, 0);
  const faulty = allTypes.reduce((n, t) => n + t.faulty_count, 0);
  const activeLoans = loans.data!.results.filter(
    (l) => l.status === "out" || l.status === "overdue",
  );
  const overdue = activeLoans.filter((l) => l.status === "overdue" || l.is_overdue);

  return (
    <>
      <h1>Overblik</h1>
      <div className="grid">
        <article>
          <h2>{available}</h2>
          <p>Ledige enheder</p>
        </article>
        <article>
          <h2>{activeLoans.length}</h2>
          <p>Aktive udlejninger</p>
        </article>
        <article>
          <h2 style={{ color: overdue.length ? "var(--pico-del-color)" : undefined }}>
            {overdue.length}
          </h2>
          <p>Overskredne</p>
        </article>
        <article>
          <h2 style={{ color: faulty ? "var(--pico-del-color)" : undefined }}>{faulty}</h2>
          <p>Defekte enheder</p>
        </article>
      </div>

      <p>
        <Link to="/inventory" role="button" className="secondary">
          Til lagerstatus
        </Link>{" "}
        <Link to="/scan" role="button" className="secondary outline">
          Scan en kode
        </Link>
      </p>
    </>
  );
}
