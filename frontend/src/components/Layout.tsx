import { NavLink, Outlet } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";

export function Layout() {
  const { user, logout } = useAuth();
  return (
    <>
      <header className="container">
        <nav>
          <ul>
            <li>
              <strong>
                <NavLink to="/">Loadout</NavLink>
              </strong>
            </li>
          </ul>
          <ul>
            <li><NavLink to="/inventory">Lager</NavLink></li>
            <li><NavLink to="/containers">Kasser</NavLink></li>
            <li><NavLink to="/loans">Udlejninger</NavLink></li>
            <li><NavLink to="/picklists">Pluklister</NavLink></li>
            <li><NavLink to="/scan">Scan</NavLink></li>
            <li>
              <a href="/admin/" target="_blank" rel="noreferrer">Admin</a>
            </li>
            <li>
              <a
                href="#"
                onClick={(e) => {
                  e.preventDefault();
                  void logout();
                }}
              >
                Log ud ({user?.username})
              </a>
            </li>
          </ul>
        </nav>
      </header>
      <main className="container">
        <Outlet />
      </main>
    </>
  );
}
