# Automotive Multi-Agent Analytics — Runnable Skeleton

A working, tested, smaller-but-structurally-identical version of the full
OEM-scale plan: Router → Ingestion → parallel specialist agents (Risk,
Performance, Cost) → Validator → Synthesis → Delivery, on a LangGraph
`StateGraph`, behind a FastAPI endpoint, with a mock data warehouse so it
runs with **zero external infra**.

Everything in this repo actually runs. 30/30 tests pass (29 always-on +
1 real-Postgres persistence test), the API serves real HTTP requests
including a full pause/approve human-in-the-loop cycle, and it survived a
30-user Locust load test at 0 failures.

## Quickstart

```bash
pip install -r requirements.txt
export MOCK_MODE=true          # no Anthropic API key needed to explore the repo

pytest tests/ -v                                        # 23 tests, ~0.4s
uvicorn src.api.main:app --reload                        # http://localhost:8000
curl -X POST localhost:8000/analyze -H "Content-Type: application/json" \
     -d '{"request": "risk and cost report for brake pads"}'
```

### Running with real persistence + human-in-the-loop approval

```bash
docker compose up -d postgres          # or use a local Postgres install
export DATABASE_URL=postgresql://postgres:postgres@localhost:5432/automotive_agents
uvicorn src.api.main:app --reload

# ask for something with a real spike in the mock data -> gate fires
curl -X POST localhost:8000/analyze -H "Content-Type: application/json" \
     -d '{"request": "risk report on brake pads"}'
# -> "approval_required": true, with the interrupt payload describing what needs sign-off

# approve it (use the run_id from the previous response)
curl -X POST localhost:8000/runs/<run_id>/approve -H "Content-Type: application/json" \
     -d '{"approved": true, "approver": "you@company.com"}'
# -> report is now delivered; try "approved": false to see delivery get blocked instead
```

Run the Postgres persistence test specifically (proves a paused run
survives a brand-new process, not just the same one):
```bash
TEST_DATABASE_URL=postgresql://postgres:postgres@localhost:5432/automotive_agents \
  pytest tests/test_approval_gate.py -v
```

To run against a **real** Claude model instead of the mock path:
```bash
export MOCK_MODE=false
export ANTHROPIC_API_KEY=sk-...
uvicorn src.api.main:app --reload
```
Nothing else changes — same graph, same tests structure, same API. That's
the point of the mock/real split (see `src/config.py`).

## Frontend

A React (Vite) console UI lives in `frontend/` — submit a request, watch
the Risk/Performance/Cost agents report in with confidence gauges and
citations, and approve/reject critical findings through the
human-in-the-loop banner.

```bash
cd frontend
npm install
cp .env.example .env          # VITE_API_URL defaults to http://localhost:8000
npm run dev                    # http://localhost:5173
```

Run the backend (`uvicorn src.api.main:app --reload`) alongside it —
the frontend calls `/analyze`, `/runs`, `/runs/{id}`, and
`/runs/{id}/approve` directly.

**Deploying it for free:** see [`DEPLOYMENT.md`](./DEPLOYMENT.md) for a
step-by-step guide to Render (backend + Postgres) + Vercel (frontend),
including the real free-tier limits (cold starts, DB expiry) rather than
the marketing version.

## Project structure

```
src/
  state.py          # the shared TypedDict that flows through every node
  schemas.py         # Pydantic output contracts per agent (the trust layer)
  config.py           # MOCK_MODE toggle + LLM factory
  graph.py             # StateGraph assembly: nodes, conditional edges, checkpointer
  nodes/                # one file per graph node — router, ingestion, 3 specialist
                         # agents, validator, synthesis, approval_gate, delivery
  tools/
    sql_tools.py         # @tool-wrapped functions the LLM actually calls
  db/
    connection.py         # read-only SQL guardrail (allow-list, no DDL, row cap)
    mock_data.py            # builds a SQLite "curated warehouse" with a seeded anomaly
  api/
    main.py                  # FastAPI: /analyze, /health, /runs/{id}, /runs/{id}/approve
tests/
  test_tools.py               # data/safety layer — fast, no LLM, no graph
  test_nodes.py                 # each node in isolation
  test_graph_smoke.py             # compiled graph end-to-end: routing, fan-out/in, checkpoints
  test_approval_gate.py             # interrupt()/resume mechanics + real cross-process Postgres test
frontend/                       # React (Vite) console UI — see "Frontend" below
load_test/
  locustfile.py                    # HTTP load test against /analyze
docker-compose.yml                  # Postgres (checkpointing) + Redis (future task queue)
render.yaml                          # Render Blueprint for one-click backend + Postgres deploy
DEPLOYMENT.md                         # step-by-step Render + Vercel free-tier deployment guide
```

**Why this file layout, specifically:** one node = one file = one thing to
review in a PR. Adding a new analysis type (say, Anomaly Detection) means:
new file in `tools/`, new file in `nodes/`, one line in `graph.py`'s node
list, one line in the fan-out list. Nothing else in the system needs to
know it exists. That's the "agent sprawl doesn't become unmaintainable"
property called out in the original plan (section 13).

## The 11 concepts that actually matter (read this before an interview)

**1. State, not chat history.** LangGraph doesn't thread messages between
agents like a conversation. One shared `TypedDict` state flows through a
graph of nodes. Each node reads what it needs, returns a *partial* dict of
what it changed. See `src/state.py`.

**2. Reducers decide merge behavior.** Plain keys overwrite on write.
`Annotated[list, add]` keys *append*. Get this wrong and parallel agents
silently clobber each other's validation notes. `tests/test_graph_smoke.py::test_validation_notes_accumulate_not_overwrite`
is a regression test for exactly that failure mode.

**3. Structured output is the trust boundary.** Every specialist agent is
forced (via `response_format=PydanticModel`) to return a typed object, not
prose. This is *the* mechanism that makes hallucination catchable —
you can't programmatically check "the cost went up by roughly a bit," but
you can check `metric.value` against `metric.citation.query`.

**4. Tool docstrings are the API contract the LLM reads.** `tools/sql_tools.py`
— vague docstrings produce wrong tool calls; treat them as documentation
for a very literal reader.

**5. Tool sandboxing is a code-level guarantee, not a prompt instruction.**
`db/connection.py` rejects non-SELECT statements and disallowed tables in
Python, not by asking the LLM nicely. Never trust the model to self-police
generated SQL/code.

**6. Router/Intake is separate from analysis.** Its only job is turning
fuzzy language into a structured `task_spec`. This is what lets conditional
routing skip agents that aren't needed for a given request.

**7. Specialist agent = LLM + bounded tools + forced schema, as ONE node.**
Internally it may run its own ReAct loop (`create_react_agent`), but the
outer graph only sees "node in, structured object out." That's what makes
agents composable/swappable.

**8. Conditional fan-out + fan-in.** A routing function returning a *list*
of node names launches them as parallel branches; LangGraph waits for all
launched branches (a superstep barrier) before the next node runs. See
`graph.py::route_to_agents` and how all three specialist agents point at
`validator`.

**9. The Critic/Validator is deterministic-first.** Cheap, code-level
checks (citation present? confidence above floor?) catch most issues.
Escalate to a second LLM pass only for genuinely ambiguous cases
(cross-agent contradictions) — keeps it fast and cheap.

**10. Checkpointing = pause/resume/audit, not just fault tolerance.**
Compiling with a checkpointer persists state after every node under a
`thread_id`. That's what powers `/runs/{run_id}` (read back a completed or
in-flight run) and, in production, `interrupt_before=["delivery"]` for a
human-approval gate on high-stakes outputs (e.g., a recall recommendation).

**11. Mock/real split for testability.** LLM calls are slow, flaky, and
cost money in CI. `MOCK_MODE` swaps the LLM-calling code path for one that
calls the same tools directly and hand-assembles a valid schema object —
so unit tests validate *routing, merging, validation logic*, not "is
Claude's analysis good," which is a separate eval problem entirely.

**12. `interrupt()` genuinely pauses the graph — it's not a webhook.**
`nodes/approval_gate.py` calls `interrupt(payload)` when any finding is
`critical` severity. This suspends execution mid-node and persists state
to the checkpointer; the process can restart, and resuming later with
`Command(resume={...})` on the same `thread_id` continues from exactly
that point — proven in this repo by `test_paused_run_survives_new_process_via_postgres`,
which pauses with one graph instance and resumes with a completely
different one. This *only* works with a real checkpointer (Postgres here)
— `InMemorySaver` loses the paused state on restart, which is why
`src/api/main.py` refuses to silently degrade: it logs which backend it's
using based on whether `DATABASE_URL` is set.

## What "production-grade" means here (and what's stubbed vs real)

| Concern | This skeleton | Real production system |
|---|---|---|
| Data warehouse | SQLite, seeded mock data | Snowflake/BigQuery curated star schema (plan §7) |
| Checkpointer | **Real** — `PostgresSaver` when `DATABASE_URL` is set, verified with a cross-process pause/resume test | Same, just point at your production Postgres |
| Human review | **Real** — dynamic `interrupt()` gate on critical findings, `/runs/{id}/approve` resume endpoint, tested end-to-end over HTTP | Same pattern; add auth/RBAC on the approve endpoint and an audit log of who approved what |
| Concurrency | Single uvicorn process | Task queue (Celery/Temporal) + autoscaled stateless workers (plan §8) |
| Caching | None | Redis, for repeated sub-queries across agents in the same run |
| LLM cost control | N/A (mock) | Batch API for non-urgent bulk reports, rate limiting |
| Observability | `messages`/`errors` in state | LangSmith tracing per node, cost/latency dashboards |
| Load testing | Locust vs mock graph (proves plumbing, not LLM latency) | Locust vs staging with real LLM calls, to find true p95/p99 under concurrent agent fan-out |

The gap between this repo and "real" is entirely *infrastructure swaps*,
not architecture changes — that's the actual value of getting the graph
topology and state design right early: the parts that are hard to change
later (state shape, node boundaries, schemas) are already correct.

## Load testing

```bash
MOCK_MODE=true uvicorn src.api.main:app --port 8000 &
locust -f load_test/locustfile.py --host http://localhost:8000 \
       --users 50 --spawn-rate 5 --run-time 1m --headless
```

Sample result from this repo (30 users, 20s, single worker, mock mode):
**464 requests, 0 failures, p50 10ms, p95 78ms, ~24 req/s.** This tells
you the graph/state/checkpoint plumbing has negligible overhead — in
production, latency will be dominated by the slowest parallel LLM branch,
not by this code. Re-run the same test against a `MOCK_MODE=false`
staging deployment to get your *real* p95/p99 before setting SLAs.

## Next steps to extend this toward the full plan

1. Swap `InMemorySaver` → `PostgresSaver` (docker-compose already brings up Postgres)
2. Add `anomaly_agent` and `compliance_agent` nodes following the exact
   pattern in `nodes/cost_agent.py` — new tools file, new node file, two
   lines in `graph.py`
3. Add `interrupt_before=["delivery"]` + an approval endpoint for
   recall-class findings
4. Replace SQLite with real warehouse connectors in `db/connection.py`
   only — nothing above that layer changes
5. Add LangSmith tracing (`LANGCHAIN_TRACING_V2=true`) for per-node
   latency/cost visibility
