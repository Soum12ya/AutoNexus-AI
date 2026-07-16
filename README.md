<div align="center">

# ⚡ AutoNexus AI

### Multi-Agent Automotive Fleet Analytics Engine

**LangGraph orchestration · Parallel specialist agents · Human-in-the-loop safety gate · Real-time console**

![Tests](https://img.shields.io/badge/tests-30%2F30%20passing-brightgreen)
![Backend](https://img.shields.io/badge/backend-FastAPI%20%2B%20LangGraph-009688)
![Frontend](https://img.shields.io/badge/frontend-React%20%2B%20Vite-646CFF)
![Persistence](https://img.shields.io/badge/checkpointing-PostgreSQL-336791)
![License](https://img.shields.io/badge/license-MIT-informational)

[Architecture](#-architecture) · [Features](#-features) · [Quickstart](#-quickstart) · [API](#-api-reference) · [Testing](#-testing) · [Load Testing](#-load-testing) · [Deployment](#-deployment)

</div>

---

## Overview

**AutoNexus AI** routes a natural-language analytics request (*"risk report
on brake pads"*, *"full quarterly analytics update"*) through a graph of
specialist LLM agents — Risk, Performance, and Cost — running in
parallel against a curated data warehouse. Every finding is
schema-validated, cross-checked by a deterministic validator, and
synthesized into an executive report. Findings severe enough to warrant a
safety action pause the workflow for **human sign-off** before delivery —
genuinely, at the process level, surviving a server restart.

It's built to answer a specific question honestly: *what does a
production-shaped LangGraph multi-agent system actually look like, beyond
a notebook demo?* Every claim in this README is backed by a test in the
repo or a command you can run yourself.

---

## 🏗 Architecture

```mermaid
graph TB
    subgraph Client
        FE["React Frontend (Vite)<br/>console + report view + approval UI"]
    end

    subgraph API["API Layer — FastAPI"]
        EP1["POST /analyze"]
        EP2["POST /runs/{id}/approve"]
        EP3["GET /runs, /runs/{id}"]
    end

    subgraph Orchestration["Orchestration Layer — LangGraph"]
        GRAPH["Compiled StateGraph<br/>(router → agents → validator → synthesis → approval → delivery)"]
        CKPT[("Checkpointer<br/>Postgres or InMemory")]
    end

    subgraph Agents["Specialist Agents"]
        RISK["Risk Agent"]
        PERF["Performance Agent"]
        COST["Cost Agent"]
    end

    subgraph Data["Data Layer"]
        TOOLS["@tool functions"]
        GUARD["Read-only SQL guardrail"]
        DB[("Warehouse")]
    end

    FE -->|HTTP JSON| API
    EP1 --> GRAPH
    EP2 --> GRAPH
    EP3 --> GRAPH
    GRAPH <--> CKPT
    GRAPH --> RISK & PERF & COST
    RISK & PERF & COST --> TOOLS
    TOOLS --> GUARD
    GUARD --> DB
```

### The agent workflow (exported directly from the compiled graph)

<div align="center">
<img src="https://github.com/user-attachments/assets/a8c87be8-b16e-4bcc-8f77-368a10a8630f" alt="AutoNexus AI LangGraph workflow diagram" width="480"/>
</div>

Dashed edges are **conditional** — decided at runtime by a routing
function. Solid edges are unconditional. Two conditional decision points
matter most:

1. **`ingestion → {risk_agent, performance_agent, cost_agent}`** — a
   fan-out where the router decides *which* agents actually need to run
   based on the request (a cost-only question never spins up the Risk
   agent).
2. **`synthesis → {approval_gate, delivery}`** — most runs skip straight
   to delivery. Only requests where a specialist flags a `critical`
   finding route through `approval_gate`, which calls LangGraph's
   `interrupt()` and genuinely pauses the graph until a human resumes it.

---

## ✨ Features

- **Parallel multi-agent analysis** — Risk, Performance, and Cost agents run concurrently, each an LLM bound to a narrow toolset and forced to return a validated Pydantic schema, not free-form prose
- **Deterministic validation layer** — every metric is checked for a citation and a confidence floor before it reaches a report
- **Human-in-the-loop approval gate** — critical findings pause the workflow via a real `interrupt()`/`Command(resume=...)` cycle, persisted in Postgres so it survives a restart
- **SQL sandboxing** — agents never touch raw SQL; a code-level guardrail rejects anything that isn't a `SELECT` against an allow-listed table
- **Full audit trail** — every run's validation notes, confidence scores, and node-by-node message trail are queryable after the fact via checkpoint time-travel
- **React console UI** — instrument-panel styled dashboard with live confidence gauges, severity-coded finding cards, and a hazard-stripe approval banner
- **Mock/real LLM split** — the entire pipeline runs and is fully testable with zero LLM calls (`MOCK_MODE=true`); flip one env var for real Claude-backed analysis

---

## 🖥 Screenshots

<div align="center">
<img src="https://github.com/user-attachments/assets/c175fde3-ad6a-4417-9785-a7d2c7dcf92f"  alt="AutoNexus AI console showing a completed multi-agent analysis run" width="900"/>
<p><em>A completed "full quarterly analytics update" run — three agent panels with confidence gauges, an approved human-in-the-loop banner, metric citations, and the validation trail.</em></p>
</div>

---

## 🧱 Tech stack

| Layer | Technology | Why |
|---|---|---|
| Agent orchestration | **LangGraph** (`StateGraph`) | explicit state machine, native parallel fan-out/fan-in, real pause/resume via `interrupt()` |
| LLM | **Claude** (via `langchain-anthropic`) | structured tool-calling with `response_format` for schema-forced agent output |
| Backend API | **FastAPI** | async-native, Pydantic-first request/response models, auto-generated OpenAPI docs |
| Persistence | **PostgreSQL** (`langgraph-checkpoint-postgres`) | durable checkpoints — required for the approval gate to survive a restart |
| Data validation | **Pydantic v2** | forces every agent finding into a typed, citation-carrying schema |
| Frontend | **React + Vite** | component-based console UI, fast local iteration |
| Load testing | **Locust** | HTTP load testing against `/analyze` and `/health` |
| Local dev data store | **SQLite** | zero-infra mock warehouse standing in for a real curated warehouse |
| Deployment (soon) | **Render** (backend + Postgres) / **Vercel** (frontend) | free-tier, git-push deploys |

---

## 🚀 Quickstart

```bash
# 1. clone & enter
git clone https://github.com/Soum12ya/AutoNexus-AI autonexus-ai && cd autonexus-ai

# 2. backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env                    # MOCK_MODE=true by default — no API key needed
pytest tests/ -v                         # 30/30 passing
uvicorn src.api.main:app --reload        # http://localhost:8000

# 3. frontend (new terminal)
cd frontend
npm install
cp .env.example .env
npm run dev                               # http://localhost:5173
```

Full step-by-step install (venv, Postgres setup options, LangGraph
workflow verification commands) lives in
[`BUILD_TEST_DEPLOY_GUIDE.md`](./BUILD_TEST_DEPLOY_GUIDE.md).

### Docker (Postgres checkpointer)

The approval gate's persistence needs real Postgres. Bring it up with:

```bash
docker compose up -d postgres
# DATABASE_URL=postgresql://postgres:postgres@localhost:5432/automotive_agents
```

`docker-compose.yml` also defines a `redis` service, reserved for a
future task-queue addition — not required for anything currently in the
repo.

---

## 📡 API reference

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/health` | liveness check |
| `POST` | `/analyze` | submit a request; runs the full graph, returns findings + report (or pauses for approval) |
| `GET` | `/runs` | list recent runs (in-memory index) |
| `GET` | `/runs/{run_id}` | read back any run's checkpointed state — works even mid-pause |
| `POST` | `/runs/{run_id}/approve` | resume a paused run with `{"approved": bool, "approver": str, "reason": str}` |

Interactive OpenAPI docs are auto-generated by FastAPI at `/docs` once the
backend is running.

```bash
curl -X POST http://localhost:8000/analyze \
  -H "Content-Type: application/json" \
  -d '{"request": "risk report on brake pads"}'
```

---

## ✅ Testing

```bash
export MOCK_MODE=true
export TEST_DATABASE_URL=postgresql://postgres:postgres@localhost:5432/automotive_agents  # optional
pytest tests/ -v
```

```
tests/test_tools.py .......... [SQL guardrail, tool output shape]
tests/test_nodes.py .......... [each node in isolation]
tests/test_graph_smoke.py .... [routing, parallel fan-out/fan-in, checkpoint persistence]
tests/test_approval_gate.py .. [interrupt/resume mechanics + real cross-process Postgres test]

30 passed in 0.76s
```

| Suite | What it proves |
|---|---|
| `test_tools.py` | The SQL guardrail rejects DDL/DML and disallowed tables; tools return the expected shape |
| `test_nodes.py` | Router keyword-routing, mock agent outputs validate against Pydantic schemas, validator catches missing citations / low confidence |
| `test_graph_smoke.py` | Conditional fan-out selects only the requested agents; the `Annotated[list, add]` reducer genuinely accumulates instead of overwriting; checkpointer persists across a fresh graph instance |
| `test_approval_gate.py` | `interrupt()`/`Command(resume=...)` mechanics, approve vs. reject paths, and — with `TEST_DATABASE_URL` set — a run paused by one process resumed by a completely different one |

No test hits a real LLM. `MOCK_MODE=true` swaps the LLM-calling code path
for one that calls the same tools directly and hand-assembles a valid
schema object, so the suite validates *routing, state-merging, and
validation logic* in well under a second, not "is the model's analysis
good" — a separate eval problem entirely.

---

## 📊 Load testing

```bash
uvicorn src.api.main:app --port 8000 &
locust -f load_test/locustfile.py --host http://localhost:8000 \
       --users 50 --spawn-rate 5 --run-time 1m --headless
```

### Results

| Type | Endpoint | p50 | p66 | p75 | p80 | p90 | **p95** | p98 | **p99** | p99.9 | p99.99 | p100 | # reqs |
|---|---|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|
| POST | `/analyze` | 760ms | 1000ms | 1200ms | 1300ms | 1500ms | **1700ms** | 2000ms | **5400ms** | 5500ms | 5600ms | 5600ms | 1071 |
| GET | `/health` | 4ms | 6ms | 6ms | 6ms | 8ms | **11ms** | 22ms | **28ms** | 63ms | 63ms | 63ms | 214 |
| **Aggregated** | | 600ms | 940ms | 1100ms | 1200ms | 1400ms | **1700ms** | 2000ms | **5300ms** | 5500ms | 5600ms | 5600ms | 1285 |

**0 failures across 1,285 requests.**

**Key numbers for capacity planning:**
- **`/analyze` p95 = 1.7s**, **p99 = 5.4s** — this is the endpoint that
  runs the full graph (router → parallel agents → validator → synthesis),
  so its latency reflects real orchestration work, not just HTTP overhead
- **`/health` p95 = 11ms**, **p99 = 28ms** — confirms the API layer
  itself adds negligible overhead; almost all `/analyze` latency comes
  from the graph execution, not FastAPI/routing
- **Notable tail jump**: p98 (2000ms) to p99 (5400ms) on `/analyze` is a
  ~2.7x jump in one percentile step — a classic signature of resource
  contention (e.g., a shared connection pool, GC pause, or a slow
  straggler branch in the parallel fan-out) rather than a uniformly
  distributed slowdown. Worth profiling per-node latency before scaling
  traffic further.

---

## 📁 Project structure

```
AutoNexus-AI/
│
├── src/                             Backend — LangGraph orchestration engine
│   ├── state.py                       shared TypedDict flowing through every node
│   ├── schemas.py                     Pydantic output contracts per agent
│   ├── config.py                      MOCK_MODE toggle + LLM factory
│   ├── graph.py                       StateGraph assembly, conditional edges, checkpointer
│   │
│   ├── nodes/                       one file per graph node
│   │   ├── router.py                  classifies request → task_spec
│   │   ├── ingestion.py               prepares data-access scope
│   │   ├── risk_agent.py            ┐
│   │   ├── performance_agent.py     ├─ specialist agents (run in parallel)
│   │   ├── cost_agent.py            ┘
│   │   ├── validator.py               citation + confidence checks
│   │   ├── synthesis.py               report assembly
│   │   ├── approval_gate.py           human-in-the-loop interrupt()
│   │   └── delivery.py                terminal node
│   │
│   ├── tools/
│   │   └── sql_tools.py               @tool-wrapped functions the LLM calls
│   │
│   ├── db/
│   │   ├── connection.py              read-only SQL guardrail
│   │   └── mock_data.py               mock warehouse (SQLite)
│   │
│   └── api/
│       └── main.py                    FastAPI: /analyze, /runs, /runs/{id}/approve
│
├── tests/                           30 tests across 4 files — see Testing above
│   ├── test_tools.py
│   ├── test_nodes.py
│   ├── test_graph_smoke.py
│   └── test_approval_gate.py
│
├── frontend/                        React (Vite) console UI
│   └── src/
│       ├── App.jsx                    console + report view + approval UI
│       └── components/                Gauge, AgentPanel, FindingCard, ApprovalBanner…
│
├── load_test/
│   └── locustfile.py                 Locust load test
│
├── docs/
│   └── screenshots/                  README assets
│
├── docker-compose.yml               Postgres + Redis for local dev
├── render.yaml                      Render Blueprint (backend + Postgres)
└── README.md
```

---

## ☁️ Deployment

Free-tier deployment to **Render** (backend + Postgres) and **Vercel**
(frontend) — full walkthrough with exact free-tier limits (cold starts,
DB expiry) in [`DEPLOYMENT.md`](./DEPLOYMENT.md).

```bash
# Render: New → Blueprint → point at this repo (reads render.yaml)
# Vercel: Add New Project → Root Directory = frontend → set VITE_API_URL
```

---

## 🔭 Future improvements

- Additional specialist agents (Anomaly Detection, Compliance) — the
  pattern is copy-paste: new tool file, new node file, two lines in `graph.py`
- Swap the SQLite mock warehouse for a real curated warehouse connection
  (only `src/db/connection.py` changes)
- LangSmith tracing for per-node latency/cost visibility, to investigate
  the p99 tail latency noted above
- Task queue (Celery/Temporal) for horizontal worker scaling beyond a
  single FastAPI process
- Redis caching for repeated sub-queries within a run
- Auth/RBAC on the `/runs/{id}/approve` endpoint with an audit log of
  who approved what

---

## 📄 License

MIT — see [`LICENSE`](./LICENSE).
