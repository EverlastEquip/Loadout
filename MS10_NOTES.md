# MS10 — Docker/CI hardening: expansion notes (post MS9.5)

MS9.5 added a React SPA (`frontend/`) on a DRF API (`/api/`). MS10 must now
package and serve both as **one image, one deploy**. These are the concrete
changes to make in MS10 (per addendum §9), plus one decision to resolve.

## 1. Multi-stage Dockerfile

- **Stage 1 (Node):** `node:22-slim`, `npm ci` + `npm run build` in `frontend/`
  → produces `frontend/dist/`.
- **Stage 2 (Python):** existing Python image. `COPY --from` the built
  `frontend/dist/` into a location `collectstatic` picks up (see §2). Keep the
  WeasyPrint system libs (Pango/Cairo/GDK-Pixbuf/libglib2.0-0/libpangoft2 — same
  set already pinned in `.github/workflows/ci.yml`).

## 2. Serve the SPA same-origin (WhiteNoise + catch-all)

- Add **WhiteNoise** (`whitenoise` dep + middleware right after
  `SecurityMiddleware`); use the compressed-manifest static storage.
- Make `collectstatic` include the React build: add `frontend/dist/assets` to
  `STATICFILES_DIRS`, and serve `index.html` for the SPA.
- **Catch-all view:** a Django view that returns the SPA `index.html` for any
  path that is **not** `/api/...`, `/admin/...`, `/static/...`, `/media/...`, or
  `/r/...`. Register it **last** in `loadout/urls.py`.
- The SPA already uses **relative `/api` paths** and `BrowserRouter`, so this
  works without code changes once the catch-all serves `index.html`.

## 3. Resolver `/r/<code>` → SPA deep link

- Today `core.views.resolve` redirects to the **server-rendered** detail URLs
  (`/assets/<pk>/`, etc.). In MS10, point it at the SPA deep links instead
  (`/assets/<pk>` without trailing slash, `/containers/<pk>`, `/loans/<pk>`,
  `/picklists/<pk>`) so a QR scan lands in the SPA. The API resolver
  (`GET /api/resolve/<code>/`) already returns `{type, id, url}` for in-app use.

## 4. CI: add the frontend (gate image on BOTH suites)

- New job `frontend-test`: `actions/setup-node`, `npm ci` + `npm run build` +
  `npm test` (Vitest) in `frontend/`.
- `build-image` must `needs: [test, frontend-test]` so the image only builds
  when **both** the API (pytest) and frontend (Vitest) suites pass.
- Keep the WeasyPrint apt step in the `test` job (PDF tests render in CI).

## 5. DECISION TO RESOLVE: server-rendered views vs the SPA catch-all

The repo still has the **server-rendered, Pico-styled Django views**
(`/inventory/`, `/assets/<pk>/`, `/containers/<pk>/`, `/loans/`, `/picklists/`,
`/locations/`) from before the SPA. Once the MS10 catch-all serves the SPA at
the root, these collide. Options:

- **(A) Retire them** — delete the server-rendered views/templates/urls (keep
  the admin). The SPA is the everyday UI; the resolver points at SPA routes.
  Simplest, no duplication. *Recommended.*
- **(B) Keep as no-JS fallback** under a prefix (e.g. `/legacy/...`) and have
  the catch-all exclude that prefix. More to maintain.

Pick one at the start of MS10. If (A), also remove the now-unused HTML templates
under `templates/{assets,containers,loans,locations,documents}/` (the **PDF**
templates under `templates/documents/pdf/` and the **admin** intermediate-action
templates must stay — they back endpoints the SPA still calls).

## 6. Dev vs prod recap

- **Dev:** Django `:8000` + Vite `:5173` (Vite proxies `/api`,`/admin`,`/static`,
  `/media`). Documented run commands belong in the README (MS10).
- **Prod:** single image; entrypoint `migrate → collectstatic → gunicorn`;
  WhiteNoise serves the bundle; SQLite + media on the mounted volume (unchanged
  base-spec hard rule).
