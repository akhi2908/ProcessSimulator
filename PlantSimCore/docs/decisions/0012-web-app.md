# 0012: A web app (FastAPI + React) for site stores

**Context.** The Streamlit viewers work, but look like a Streamlit app: page reruns, a fixed widget set and a 2 s
refresh that redraws everything. The site is shown to customers as a product (PlantSim), with the customer's name
and logo, so it needs a designed, fast UI (mockup approved 2026-12-08).
**Decision.** `plantsim.api` is a FastAPI service over the `Historian` client and `live.submit`, read-only except
`POST /api/commands`; `plantsim serve <site.sqlite>` runs it and serves the built front end. `web/` (repo root) is a
React + TypeScript app (Vite, uPlot charts), polling the API every 2 s. It reads site stores only (replayed or
live); P&ID, DCS and physics come from each unit's existing `app/pid.py`, `app/dcs.py` and description, unchanged.
Customer name, logo and site name are front-end branding (`web/src/brand.ts`), not store data.
**Consequences.** A second toolchain (Node) in the repo and a CI job for it. The API is the single read path for the
UI, so it gets the same tests as the client. The Streamlit viewers stay until the web app covers them, then go
(single-unit stores would be opened as one-unit sites).
