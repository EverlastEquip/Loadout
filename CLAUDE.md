# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

**Loadout** — a self-hosted asset-management and rental/loan system. Django 5.2 +
Django REST Framework API under `/api/`, a React/TypeScript SPA in `frontend/`
(Vite + Pico.css), SQLite (WAL). Session auth (no JWT). PDFs via WeasyPrint,
QR via segno, Code128 barcodes via python-barcode.

**Language convention (firm):** code, identifiers, comments, commits in
**English**; all user-facing UI text, PDF output and labels in **Danish**.

## Commands

Python runs in a local venv; on this machine Node is **not on PATH** by default.

```bash
# Backend (use the venv interpreter directly)
.venv/Scripts/python.exe -m pytest -q                       # full suite
.venv/Scripts/python.exe -m pytest tests/test_loans.py -q   # one file
.venv/Scripts/python.exe -m pytest tests/test_api.py::test_resolve_endpoint  # one test
.venv/Scripts/python.exe manage.py check
.venv/Scripts/python.exe manage.py makemigrations && .venv/Scripts/python.exe manage.py migrate
.venv/Scripts/python.exe manage.py makemigrations --check --dry-run    # CI guard: no missing migrations
.venv/Scripts/python.exe manage.py seed_demo                # rebuild demo dataset (destructive)

# Frontend (prepend Node to PATH first in bash)
export PATH="$PATH:/c/Program Files/nodejs"
cd frontend && npm ci
npm run build      # tsc --noEmit && vite build  — the type-check + build gate
npm test           # vitest (one file: npm test -- src/App.test.tsx)
npm run dev -- --port 5173 --host 127.0.0.1

# Dev loop: Django on :8000 + Vite on :5173 (Vite proxies /api,/admin,/static,/media -> :8000).
# Same-origin session cookies/CSRF "just work". Local demo login: demo / loadout.
```

**WeasyPrint native libs (Pango/Cairo/GDK-Pixbuf) are absent on Windows**, so the
two PDF-byte rendering tests **skip locally and run in CI** (libs are installed in
`.github/workflows/ci.yml`). `documents.pdf.weasyprint_available()` guards them;
keep PDF code importable so the rest of the suite still runs. **Docker is not
installed locally** — image build + volume-persistence proof happen in CI.

## Architecture

### Service layer is the source of truth for business logic
Status transitions and domain operations live in `<app>/services.py`, **not** in
views or admin. DRF viewsets (`api/views.py`) and Django admin actions both call
the same service functions — never duplicate logic. Key services:
- `service/services.py` — fault/service transitions (`report_fault`, `resolve_fault`, …).
- `loans/services.py` — `check_out_loan` / `return_loan` (mode-branching allocation,
  shortfall validated *before* any mutation), `bulk_quantity_on_loan`.
- `containers/services.py` — `pack_asset` / `unpack_asset` / `compare_packlist`.
- `assets/services.py` — `apply_stock_adjustment`, `clone_asset`, `asset_history`.

### Status vs. physical location are separate axes
`Asset.status` (available/on_loan/in_service/faulty/retired) is independent of
where it sits (`location`+`spot` **or** `container`, never both — DB CheckConstraint).

### Tracking mode (AssetType.tracking_mode: serialized | bulk)
- **serialized** — individual `Asset` rows, per-unit barcodes/faults/service/history.
- **bulk** — *no Asset rows*; stock is `AssetType.quantity_total` + a home
  location/spot + a `StockAdjustment` log. `quantity_on_loan` is **derived** from
  open loan lines; `quantity_available = total − on_loan`. Bulk types appear as one
  grouped inventory row and are consumed by quantity on loans.

### Codes, barcodes, resolver
`core/codes.py` centralizes all code generation (counter-backed via
`core.models.CodeSequence`; numbers never reused). Two schemes coexist:
- **Numeric banded codes** (`AssetType`/`Asset`/`Container`/`Loan`/`PickList`.`number`)
  are the user-facing/barcode identity. Bands come from `settings.BARCODE_BANDS`
  (env-overridable); a number's band tells you its table.
- **Legacy prefixed codes** (`asset_tag`, `code`: `AST-…`/`CASE-…`) are kept so
  previously printed labels still resolve.
`core/resolver.py` routes numeric codes by band and falls back to prefix. Two
resolver endpoints: `GET /r/<code>/` (Django redirect into the SPA) and
`GET /api/resolve/<code>/` (returns `{type,id,url}`). Code128 rendering in
`core/barcode.py`, QR in `core/qr.py`.

### API layer
`api/` is a plain package (no models), mounted at `/api/`. `api/serializers.py`
+ `api/views.py` + `api/urls.py` (DefaultRouter). Conventions in
`REST_FRAMEWORK` settings: `SessionAuthentication` only, `IsAuthenticated`
everywhere, `PageNumberPagination`, `DjangoFilterBackend` + Search/Ordering.
Non-CRUD operations are DRF `@action`s that delegate to services. Schema via
drf-spectacular at `/api/schema/`.

### SPA served same-origin (production)
WhiteNoise serves static + the built bundle; a catch-all view (`core.views.spa`)
returns `frontend/dist/index.html` for any route that isn't `/api`, `/admin`,
`/r`, `/static`, `/media`. Vite builds with `base "/static/"` so the
content-hashed bundle is served by Django; `collectstatic` gathers it (static
storage is **non-manifest** — Vite already hashes, so manifest storage would
double-hash and break URLs). The old server-rendered Django pages were retired;
**the Django admin remains** the back-office tool for config/heavy CRUD.

### Frontend structure (`frontend/src/`)
`api/client.ts` (typed fetch + CSRF; `apiUpload` for multipart), `api/types.ts`
(hand-written, mirrors serializers), `auth/` (session context), `components/`
(semantic JSX over Pico), `features/<domain>/`. React Router + TanStack Query +
react-hook-form/zod.

### Asset audit trail
`Asset.from_db`/`save` auto-log `AssetEvent` rows on create/status-change/move;
`asset_history()` merges those with fault reports and service records for the
timeline (`/api/assets/<id>/history/`).

## Conventions

- Every model change ships a **migration**; every feature ships **tests**. Run the
  full suite after changes and keep it green. Data migrations that backfill codes
  also advance the matching `CodeSequence` (see `assets/migrations/0005`).
- Commit per feature/slice with a clear message; end commit messages with the
  `Co-Authored-By:` trailer.
- `.gitattributes` enforces LF (critical for `docker/entrypoint.sh`). `data/`
  (SQLite + media) and `frontend/node_modules`/`dist` are gitignored.
- PDF/label generation stays **server-side**; the SPA only requests endpoints.

## Specs & context

The feature specs (`loadout_spec.md`, `loadout_ms9.5_frontend.md`,
`loadout_ms11_features.md`) are the source of truth for the data model and
behaviour. `MS10_NOTES.md` documents the Docker/serving design;
`MS11_WALKTHROUGH.md` is a per-feature click-through of the latest milestone.
Milestones 1–11 are built; a **demo/review gate precedes Docker/finalize work**
in MS11 — do not touch the Dockerfile/deploy until explicitly approved.
