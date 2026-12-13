# AFTERSHOCK homepage (`apps/web`)

Single-page homepage. The hero pins while scrolling moves a rendered camera down a San Francisco block, then shakes and scores the sample building; below it, six steps: records → model → periods → shake → score → retrofit.
The numbers on the page are precomputed with the engine in `lib/engine/` for the sample building.

The simulator itself is not here yet; it gets added once the engine lands.

```bash
cd apps/web
npm install
npm run dev     # http://localhost:5173
npm run build   # type-check + production build into dist/
```

- `src/home/`: page logic and styles
- `public/street/`: the hero frames (72 camera-path frames, a 12-frame shake loop, the scored frame), rendered in Blender Cycles by `scripts/render-street.py` (`Blender -b -P scripts/render-street.py -- full`)
- `public/demo/towerA/`: the representative floor-plan data (wall density per story) and the 2023 Kahramanmaraş strong-motion record used by the demo

The demo building and several inputs (P-154 score, fragility parameters) are sample or illustrative values until the records pipeline is connected.
