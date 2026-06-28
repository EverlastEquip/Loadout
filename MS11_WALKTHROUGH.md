# MS11 — demo walkthrough

All MS11 features are built and tested. This is the **review gate**: click
through the running demo below. **No Docker/deploy work happens until you
approve** (§10/§11).

## Run it (dev)

Two processes, both already running in this session:

```bash
# 1. Django API + admin  (http://127.0.0.1:8000)
python manage.py runserver 127.0.0.1:8000

# 2. React SPA via Vite  (http://127.0.0.1:5173)  ← open this one
cd frontend && npm run dev -- --port 5173
```

Re-seed the demo data any time with: `python manage.py seed_demo`

**Open → http://127.0.0.1:5173/** · log in **`demo`** / **`loadout`**

## What to look at (per change)

### §9 Tracking mode + §2 Inventory — **Lager**
- The grouped list shows **one row per type**. `Byggestrømstavle 32A` (serialized)
  shows *ledige/total enheder*; `10m 3G1.5 kabel` (**bulk**) shows *stk.* as a
  single row — no 100 cluttering rows.
- Filters: search, category, **sporing** (per enhed/bulk), **availability**, location.
- Click **Byggestrømstavle 32A** → serialized drill-in: a **units list** with
  numeric barcodes + status filter.
- Click **10m 3G1.5 kabel** → bulk drill-in: **stock cards** (75 ledige / 100),
  bin barcode + label, a **Reguler lager** form (logged), **Lagerhistorik**, and
  the type-level custom field (Tværsnit 1.5).
- Top-right **Alle enheder** → the flat, paginated list of every serialized unit.

### §8 Numeric barcodes
- Everything shows a **numeric** code now (e.g. units `10000xx`, container
  `20000xx`, loans `30000xx`, pick lists `40000xx`, bulk bin `5000001`).
- Asset detail → **Stregkode-label (PDF)** prints a scannable **Code128**.
- **Scan** screen: type a number (e.g. a unit's `10000xx`) → it resolves and
  navigates. Old `AST-…/CASE-…` codes still resolve too (back-compat).

### §4 Loans — mixed lines, mode-branching
- **Udlejninger** → the active loan (`Festival ApS`) mixes a **serialized
  type+qty** line (2× Byggestrømstavle — note the *tildelt* unit numbers), a
  **bulk type+qty** line (25× kabel), and a **specific unit**. The bulk type's
  *ledige* dropped to 75 accordingly.
- **Ny udlejning** → build a loan: search a **type** and give a quantity, or add
  a specific unit/container. Check-out **blocks with a shortfall** if you ask for
  more than is available; return reverses it.

### §5 Inline customer
- In **Ny udlejning** (art = Udlejning) → **+ Ny kunde** adds a customer in a
  modal and selects it without leaving the flow.

### §7 Status headers + §6 Edit flows
- Open any **loan / container / pick list** → it **leads with a status header**
  (badge + key facts + primary actions at the top).
- Edit guards: a loan's notes edit any time; lines only while reserved; a
  **completed** pick list is read-only (the draft "Til festival" is editable).
- Container name/kind editable any time.

### §3 Asset options (serialized) — open a Byggestrømstavle unit
- **Klon enhed** → new unit, fresh barcode, blank serial/history.
- **Billeder** / **Bilag** → upload a photo / a document.
- **Historik** → chronological timeline (created, status changes, moves, faults,
  service) — the faulty unit shows its fault.
- Purchase/warranty fields (leverandør, garanti til) on the detail.
- **Stregkode-label (PDF)** → single Code128 label.

## Status

- Backend **158 tests + 2 PDF (CI)**; frontend **4 Vitest**; all green.
- 8 feature slices committed (tracking mode → asset options).
- **Docker/CI untouched** — finalize (image rebuild, persistence, CI gate) is
  blocked on your approval, then runs as MS11 §11.
