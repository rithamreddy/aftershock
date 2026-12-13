# AGENTS.md

Rules for every agent working in this repo.

- Read `.plans/spec.md` and the assigned issue before coding (and `shared/schema.json` once it exists).
- Inspect `git status`; create or check out a unique branch `agent/<issue-number>-<short-name>` from the latest `origin/main`. Never edit `main` directly.
- Follow file ownership. Coordinate before editing shared files or another role's module.
- Preserve provenance and uncertainty. Never invent data, citations, or accuracy claims.
- Keep changes small; run the checks the issue requires; report checks and limits honestly.
- Do not commit credentials, private data, local caches, build output, or private agent state.
- Push the task branch and open a PR when authorized. A task agent may merge its own PR only after required checks and acceptance criteria pass, with no unresolved comments or overlap.

## Layout and owners

| Path | Owner | What lives there |
| --- | --- | --- |
| `apps/web/` | C (website/demo) | Homepage (Vite + three.js). `npm run build` must pass. |
| `services/api/` | A (data/backend), B for `physics.py` | FastAPI app, pipeline, physics, and their tests in `services/api/tests/`. |
| `data/samples/` | A | Small public sample data safe to commit. |
| `docs/`, `README.md`, `.github/` | D (integration) | Setup, verification, limits, demo script. |
| `.plans/spec.md` | Team | Approved scope. |

## Checks

```bash
python3 -m unittest discover -s services/api/tests   # from repo root
cd apps/web && npm run build
```
