# Fleet Analytics Console (frontend)

React + Vite UI for the automotive multi-agent backend in `../`.

## Local development

```bash
npm install
cp .env.example .env    # set VITE_API_URL if the backend isn't on localhost:8000
npm run dev              # http://localhost:5173
```

Requires the backend running (`uvicorn src.api.main:app --reload` from
the repo root) — this app only talks to it over HTTP, no server-side code
here.

## Structure

```
src/
  api.js                 # fetch wrapper for /analyze, /runs, /runs/{id}/approve
  App.jsx                  # console (request form + run history) + main report panel
  App.css                   # shell/layout styles
  index.css                  # design tokens (color/type variables)
  components/
    Gauge.jsx                 # signature instrument-style confidence meter
    AgentPanel.jsx              # groups findings per specialist agent
    FindingCard.jsx               # one finding: severity, metrics, citations, gauge
    ApprovalBanner.jsx              # human-in-the-loop hazard-stripe approve/reject UI
    RunHistoryItem.jsx                # sidebar run list entry
```

## Deploying

See [`../DEPLOYMENT.md`](../DEPLOYMENT.md) — this app deploys to Vercel's
free Hobby tier as a static build (`npm run build` → `dist/`), pointed at
a `VITE_API_URL` environment variable for the backend.
