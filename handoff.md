# Handoff — Loadout (self-hosted asset & rental system)

**Created:** 2026-06-28
**Resume:** Paste this entire document into a new Claude chat, then say "Continue from this handoff."

## Goal
Build and maintain **Loadout**, a self-hosted asset-management + rental/loan system for physical equipment (power/lighting/sound/cables, cases, etc.). Django REST API + React SPA, SQLite, self-hosted via Docker. The full build (milestones 1–11 + MS9.5) is **complete, committed, and pushed to GitHub with green CI**. Remaining work is incremental/operational.

## Context the new Claude needs

**Stack:** Django 5.2 + Django REST Framework API under `/api/`; React/TypeScript SPA in `frontend/` (Vite + Pico.css); SQLite (WAL). Session auth + CSRF (no JWT). PDFs via WeasyPrint, QR via segno, Code128 barcodes via python-barcode. WhiteNoise serves the built SPA same-origin.

**Hard language rule:** code/identifiers/comments/commits in **English**; all user-facing UI text, PDF output, and labels in **Danish**.

**Local machine constraints (important):**
- Python venv at `.venv`; run as `.venv/Scripts/python.exe -m pytest -q`.
- **Node is NOT on the bash PATH.** Prefix every npm/node bash call with `export PATH="$PATH:/c/Program Files/nodejs"`. (Node 24 installed via winget.)
- **Docker is NOT installed locally.** Image build + volume-persistence proof happen only in CI.
- **WeasyPrint native libs (Pango/Cairo/GDK-Pixbuf) are absent on Windows** → the 2 PDF-byte rendering tests skip locally and run in CI (guarded by `documents.pdf.weasyprint_available()`). Keep PDF code importable so the rest of the suite runs.
- `gh` CLI installed at `C:\Program Files\GitHub CLI\gh.exe` (not always on bash PATH; use full path or refresh PATH in PowerShell). Authed as the **EverlastEquip** account; git credential helper configured.

**Key architecture (read CLAUDE.md for the full version):**
- **Service layer is the source of truth.** Business logic and status transitions live in `<app>/services.py`. DRF viewsets (`api/views.py`) and admin actions both call the same service functions — never duplicate logic. (`loans/services.py`, `service/services.py`, `containers/services.py`, `assets/services.py`.)
- **Status vs. physical location are separate axes.** `Asset.status` (available/on_loan/in_service/faulty/retired) is independent of placement (`location`+`spot` XOR `container`, DB CheckConstraint).
- **Tracking mode (`AssetType.tracking_mode`: serialized | bulk).** Serialized = individual `Asset` rows. Bulk = no Asset rows; stock is `AssetType.quantity_total` + home location/spot + a `StockAdjustment` log; `quantity_on_loan` is derived from open bulk loan lines; `quantity_available = total − on_loan`.
- **Numeric banded barcodes (`number` field).** Configurable bands in `settings.BARCODE_BANDS` (asset 1M, container 2M, loan 3M, picklist 4M, bulk_type 5M). Generated in `core/codes.py` (counter-backed via `core.models.CodeSequence`, never reused). Legacy prefixed codes (`asset_tag`, `code`: `AST-…`/`CASE-…`) kept for back-compat. `core/resolver.py` routes numeric by band, falls back to prefix. Two resolver endpoints: `GET /r/<code>/` (Django → SPA redirect) and `GET /api/resolve/<code>/`. Code128 in `core/barcode.py`, QR in `core/qr.py`.
- **API layer:** `api/` is a plain package (no models). `SessionAuthentication` only, `IsAuthenticated` everywhere, `PageNumberPagination`, `DjangoFilterBackend` + Search/Ordering. Non-CRUD ops are DRF `@action`s delegating to services. Schema via drf-spectacular at `/api/schema/`.
- **SPA served same-origin (prod):** WhiteNoise + a catch-all view (`core.views.spa`) returns `frontend/dist/index.html` for any route not under `/api`, `/admin`, `/r`, `/static`, `/media`. Vite builds with `base "/static/"`. Static storage is **non-manifest** (Vite already content-hashes; manifest storage would double-hash and break URLs). The old server-rendered Django pages were **retired** in MS10; the Django admin remains for config/heavy CRUD.
- **Asset audit trail:** `AssetEvent` rows log create/status-change/move/clone; `assets.services.asset_history()` merges events + fault reports + service records for the timeline at `/api/assets/<id>/history/`.

**Decisions already locked (do not re-litigate):**
- Django + DRF + React(TS) + Pico.css; session auth same-origin.
- Type model = Option B (tracking_mode); existing types migrated to serialized.
- Barcodes numeric-only, banded, Code128, server-rendered; resolver also accepts legacy prefixed codes.
- Inventory = grouped-by-type primary view + flat "all units" toggle (serialized only).
- Loan lines = type+qty (mode-branching allocation) | specific asset | container.
- PDF/label generation stays server-side; the SPA only requests endpoints. **Label-template designer is explicitly out of scope** (basic single label only).

## Progress so far
- **MS1–MS10 + MS9.5 + MS11 fully built, tested, committed.** ~30 commits.
- MS9.5 added the DRF API + React SPA (was a mid-build addendum); MS10 packaged it (multi-stage Dockerfile, WhiteNoise + catch-all, compose with `/data` volume, entrypoint migrate→collectstatic→gunicorn, CI gate). MS11 added tracking mode, numeric barcodes, grouped+flat inventory, loan type+qty allocation (with `LoanAllocation` for serialized lines), inline customer quick-add, edit flows with state guards, status-overview headers, and six asset options (photo/file attachments, history timeline, clone, warranty/purchase fields, single Code128 label).
- **Pushed to GitHub:** https://github.com/EverlastEquip/Loadout — **PUBLIC**, default branch `main`.
- **CI is green** (`.github/workflows/ci.yml`): jobs `test` (158 backend tests incl. the 2 CI-only PDF tests), `frontend-test` (Vite build + 4 Vitest), and `build-image` (multi-stage Docker build).

## Current state
- Repo on GitHub, `main` green. Local working tree matches (last commit `5669a60` "CI: build the image without publishing").
- **`build-image` is build-only (`push: false`)** — it builds the image but does NOT publish to GHCR. See blocker below.
- Both local dev servers (Django `:8000`, Vite `:5173`) were started during the session and have since been stopped on teardown — nothing is running now.
- Test counts at handoff: backend **158 passed, 2 skipped** (PDF, CI-only); frontend **4 Vitest** pass; `npm run build` clean.

## Next steps (pick per user's direction — nothing is urgent)
1. **(Optional) Enable GHCR publishing.** Requires an EverlastEquip **org admin** to set Org → Settings → Actions → General → Workflow permissions → "Read and write permissions" (and allow Actions to create packages). Then restore the publish lines in `.github/workflows/ci.yml` `build-image` job (there's a comment in the job with the exact `permissions` / `docker/login-action` / lowercase `tags` / `push` lines). Re-run CI. Alternative: a `write:packages` PAT as a repo secret bypasses the org cap.
2. **(Optional) Bump GitHub Actions** off deprecated Node 20 (warnings only): newer majors of `actions/checkout`, `actions/setup-node`. Non-urgent.
3. Continue feature work as the user requests.

## Open questions & blockers
- **GHCR publish blocked (403 Forbidden).** The org enforces read-only workflow tokens, so `packages: write` is denied even though the repo-level workflow permission was set to write (that wasn't enough → it's an org-level cap; my token has no `admin:org` to change it). This is config, not code. Resolution is org-admin-only (see Next steps #1). The user chose **build-only for now**.

## Key files & artifacts
- `CLAUDE.md` — full architecture + commands guide (authoritative; read it first).
- `loadout_spec.md`, `loadout_ms9.5_frontend.md`, `loadout_ms11_features.md` — source-of-truth specs (in the repo / referenced).
- `MS10_NOTES.md` — Docker/serving design notes. `MS11_WALKTHROUGH.md` — per-feature click-through of MS11.
- `core/codes.py` (banded numeric + legacy code gen), `core/resolver.py` (band/prefix routing), `core/barcode.py` (Code128), `core/qr.py` (segno).
- `assets/services.py` (`apply_stock_adjustment`, `clone_asset`, `asset_history`), `loans/services.py` (`check_out_loan`/`return_loan` mode-branching allocation, `bulk_quantity_on_loan`), `containers/services.py`, `service/services.py`.
- `api/serializers.py`, `api/views.py`, `api/urls.py` — the whole REST surface.
- `frontend/src/` — `api/client.ts` (typed fetch + CSRF; `apiUpload` for multipart), `api/types.ts` (hand-written, mirrors serializers), `components/StatusHeader.tsx`, `features/<domain>/`.
- `.github/workflows/ci.yml` — 3 jobs; build-image currently build-only.
- `docker/Dockerfile` (multi-stage), `docker/entrypoint.sh` (LF!), `compose.yaml` (`/data` volume).

## User preferences & working style
- **Communicates in Danish; wants deliverables/code in technical English.** Match Danish in chat unless asked otherwise (this handoff was explicitly requested in English).
- **Build in vertical slices; commit per slice/milestone** with a clear message ending in the trailer `Co-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>`.
- **Run the full test suite after each slice and keep it green** before moving on. Every model change ships a migration; every feature ships tests.
- Likes concise, scannable status reports with concrete evidence (test counts, what passed/failed). Confirm before outward/irreversible actions; flag trade-offs and give a recommendation rather than a survey.
- Wanted a **demo/review gate before Docker** in MS11 — that gate has been passed and finalize approved; no longer blocking.

## Notes for the new Claude — things to AVOID (gotchas hit this session)
- **Don't run npm/node in bash without** `export PATH="$PATH:/c/Program Files/nodejs"` first — otherwise "command not found".
- **Don't assume Docker is installed locally** — it isn't. Don't try `docker build`/`compose` locally; rely on CI.
- **Don't try to render PDFs locally** — WeasyPrint native libs are missing on Windows; PDF-byte tests must stay guarded by `weasyprint_available()` and only assert in CI. Keep PDF modules importable (lazy WeasyPrint import).
- **Don't expect a push to `main` to publish the Docker image** — the org token policy returns 403 on GHCR push; `build-image` is intentionally build-only. Re-enabling needs org-admin action (above).
- **GHCR repository names must be lowercase** — use `${GITHUB_REPOSITORY_OWNER,,}` in the tag (owner "EverlastEquip" is mixed-case).
- **Don't annotate a queryset with a name that collides with a model `@property`** (e.g. `unit_count`, `available_count`) — Django raises on setattr. Use distinct annotation names (`num_units`, `num_available`) and map via serializer `source=`.
- **segno and python-barcode SVG writers emit bytes** — write to `io.BytesIO()` and `.decode("utf-8")`, not `StringIO`.
- **pytest-django swaps the DB `NAME` to in-memory** — don't assert on `settings.DATABASES['default']['NAME']`; assert on the engine or on `MEDIA_ROOT`.
- **Vite prod base must be `/static/`** and static storage must be **non-manifest** (Vite already hashes; manifest double-hashes → 404). Catch-all serves the SPA, so `GET /` returns 200 (not a login redirect) — tests assert accordingly.
- **In Vitest, mock `api()` defensively** — TanStack Query can call it with `undefined`; guard with `path?.startsWith(...)` to avoid "Cannot read properties of undefined".
- **Don't reintroduce server-rendered Django HTML pages** — they were retired in MS10; everything user-facing goes through the SPA + `/api/`. The admin and the PDF/admin-action templates stay.
- **Don't push to `main` casually** — it triggers CI (and, once publishing is enabled, would build+publish the image). The user gates outward/deploy actions.
