# AFTERSHOCK homepage (`apps/web`)

Single-page, scroll-driven homepage: records → structural model → periods → shake → score → retrofit.
The physics (shear-building model, ASCE 7 period, Newmark integration, Hazus fragility, risk score) runs in the browser from `src/home/engine.ts`, and the equations are typeset with KaTeX.

The simulator itself is not here yet; it gets added once the engine lands.

```bash
cd apps/web
npm install
npm run dev     # http://localhost:5173
npm run build   # type-check + production build into dist/
```

- `src/home/`: page logic, styles, and the physics engine
- `src/viewer/`, `src/lib/`, `src/styles/`, `src/landing/landing.css`: 3D viewer (camera, grid, bloom) and the shared look, reused from the hophooligans prototype; the building itself is an engineer’s line drawing in `src/home/linework.ts`
- `public/demo/towerA/`: the representative floor-plan data (wall density per story) and the 2023 Kahramanmaraş strong-motion record used by the demo

The demo building and several inputs (P-154 score, fragility parameters) are sample or illustrative values until the records pipeline is connected.
