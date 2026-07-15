# Deployment Guide — Render (backend) + Vercel (frontend)

Two free-tier services, wired together: **Render** hosts the FastAPI +
LangGraph backend and a Postgres database (needed for the human-in-the-loop
approval gate to survive restarts); **Vercel** hosts the static React
frontend. Total cost: **$0**, no credit card required for either signup.

Read the "Free tier reality" callouts before you commit to this for
anything beyond a demo/portfolio deployment — they're the honest limits,
not marketing copy.

## Prerequisites

- This repo pushed to a GitHub (or GitLab/Bitbucket) repository
- A free [Render](https://render.com) account
- A free [Vercel](https://vercel.com) account

## Part 1 — Backend on Render

### Option A: One-click via Blueprint (recommended)

1. In the Render dashboard: **New → Blueprint**
2. Connect your GitHub repo. Render detects `render.yaml` at the repo
   root and shows you two resources it's about to create: the
   `automotive-multiagent-api` web service and the
   `automotive-agents-db` Postgres database, already linked via
   `DATABASE_URL`.
3. Click **Apply**. First deploy takes a few minutes (installs
   `requirements.txt`, runs `cp.setup()` on first request to create the
   checkpoint tables).
4. Once live, copy the service URL — something like
   `https://automotive-multiagent-api.onrender.com`.
5. Verify:
   ```bash
   curl https://automotive-multiagent-api.onrender.com/health
   ```

### Option B: Manual setup (if you want more control)

1. **New → PostgreSQL** → free plan → note the **Internal Database URL**
   once it's provisioned.
2. **New → Web Service** → connect your repo:
   - Runtime: `Python 3`
   - Build command: `pip install -r requirements.txt`
   - Start command: `uvicorn src.api.main:app --host 0.0.0.0 --port $PORT`
   - Plan: `Free`
3. Add environment variables on the web service:
   | Key | Value |
   |---|---|
   | `MOCK_MODE` | `true` (or `false` + `ANTHROPIC_API_KEY` for real Claude calls) |
   | `DATABASE_URL` | the Internal Database URL from step 1 |
   | `ALLOWED_ORIGINS` | `*` for now — tighten after Part 2 |
4. Deploy, then verify `/health` as above.

### Free tier reality (Render, verified mid-2026)

- **Web service**: 750 free instance-hours/workspace/month. Spins down
  after 15 minutes of no traffic; the next request pays a **~30-60s cold
  start**. Fine for a demo link, not for something you want always-warm.
- **Postgres**: 1 GB storage, and the free instance **expires 30 days
  after creation** (14-day grace period, then it's deleted). This
  matters here specifically because the approval-gate's persistence
  depends on it — plan to either upgrade the DB before day 30, or point
  `DATABASE_URL` at an external always-free Postgres like
  [Neon](https://neon.tech) instead. Nothing in the app cares which
  Postgres it talks to; it's one connection string.
- No credit card required to get to this point.

## Part 2 — Frontend on Vercel

1. In the Vercel dashboard: **Add New → Project** → import the same
   GitHub repo.
2. Vercel will try to build from the repo root — override this:
   - **Root Directory**: `frontend`
   - Framework preset: auto-detects as **Vite**
   - Build command: `npm run build` (default, leave as-is)
   - Output directory: `dist` (default, leave as-is)
3. Add an environment variable:
   | Key | Value |
   |---|---|
   | `VITE_API_URL` | your Render backend URL from Part 1, e.g. `https://automotive-multiagent-api.onrender.com` |
4. Click **Deploy**. You'll get a URL like
   `https://your-project.vercel.app`.

### Free tier reality (Vercel Hobby, verified mid-2026)

- Free forever, no credit card, **but restricted to non-commercial/
  personal use** per Vercel's terms — fine for a portfolio/demo, not for
  something monetized.
- 100 GB bandwidth/month, ~100K function invocations/month — this app is
  a static SPA with zero serverless functions, so realistically you will
  not come close to either limit.
- No spin-down/cold-start behavior for static hosting (that's a
  backend/Render concern, not a Vercel one).

## Part 3 — Connect them (CORS)

Right now the backend's `ALLOWED_ORIGINS=*` accepts requests from
anywhere, which works but is loose. Tighten it once you have the real
Vercel URL:

1. Back in Render, open the web service → **Environment**
2. Set `ALLOWED_ORIGINS` to your exact Vercel URL, e.g.
   `https://your-project.vercel.app`
3. Save — Render redeploys automatically on env var change.

(`src/api/main.py` already reads `ALLOWED_ORIGINS` as a comma-separated
list, so you can add both your Vercel prod URL and a Vercel preview URL
if you want previews to work too.)

## Part 4 — Verify the full flow

Open your Vercel URL. You should see the console load with
`backend online` in the top-left. Try the **"risk report on brake
pads"** sample chip — it's calibrated to trigger the human-in-the-loop
approval gate, so you can verify the whole pipeline including the
Postgres-backed pause/resume in one click.

If `backend online` never appears:
- Check the browser console for a CORS error → `ALLOWED_ORIGINS` doesn't
  match your Vercel URL exactly (scheme + host, no trailing slash)
- Check Render's logs for the service — a cold start can take up to a
  minute on the free tier; the first request after idle may simply be
  slow, not broken

## Going beyond free tier

| If you need... | Do this |
|---|---|
| No cold starts | Render Starter plan (~$7/mo) removes the 15-min spin-down |
| Postgres that doesn't expire | Neon's free tier is permanent; swap `DATABASE_URL` |
| Real Claude analysis, not mock | Set `MOCK_MODE=false` + `ANTHROPIC_API_KEY` on Render |
| Commercial use of the frontend | Vercel Pro ($20/mo) — Hobby is personal-use only per ToS |
| Multiple workers / higher throughput | Render's paid web service plans support more concurrency; see the load-testing section in the main README for how to size it |
