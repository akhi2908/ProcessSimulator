# PlantSim web app

The front end of `plantsim serve` (PlantSimCore ADR 0012): React + TypeScript, uPlot charts, polling the
`plantsim.api` service every 2 s. It reads site stores (replayed or live).

```bash
npm ci
npm run build          # web/dist, served by `plantsim serve <site.sqlite>`
npm test               # unit tests (vitest)
npm run typecheck
npm run dev            # hot reload on :5173; run `plantsim serve <site.sqlite>` on :8000 for the API
```

Customer name, logo, site name and the key-value tiles are in `src/brand.ts`.
