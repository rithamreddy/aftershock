# AFTERSHOCK web app (Role C)

## Run

```bash
cd apps/web
npm install
npm run dev        # http://localhost:3000
npm test           # model self-check + Playwright smoke test (uses local Chrome; CI: npx playwright install chromium)
```

## Starter code (declared)

Scaffolded during the event with `npx create-next-app@latest` (Next.js 16, TypeScript, App Router, ESLint). Everything else in this folder was written during the hackathon.

## What is here

- `fixtures/building.sample.json`: **placeholder** fixture in the shared contract shape (`.plans/spec.md`). Every fact is `unknown` until Role A's verified `building.json` replaces it.
- `lib/model.ts`: **placeholder** educational model (3-mass shear building, synthetic input) so the UI runs end to end. To be replaced by Role B's model and input.
- `components/`: building card, evidence panel, illustrative scenario (animation + plot + hypothetical comparison), follow-up checklist/report.

## AI tools

Built with Claude Code (Anthropic) assisting the Role C developer.
