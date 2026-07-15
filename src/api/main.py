"""
API layer. Thin on purpose -- it only translates HTTP <-> graph.invoke().
All the logic lives in the graph/nodes so it's testable without HTTP at all.
"""
import os
import uuid
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from langgraph.types import Command

from src.graph import build_graph, build_postgres_checkpointer

DATABASE_URL = os.environ.get("DATABASE_URL", "")
# Comma-separated list, e.g. "https://your-app.vercel.app,http://localhost:5173"
ALLOWED_ORIGINS = [o.strip() for o in os.environ.get("ALLOWED_ORIGINS", "*").split(",")]

if DATABASE_URL:
    # Production path: real persistence, so a paused approval_gate run
    # survives a restart and /runs/{id}/approve can resume it later.
    _checkpointer = build_postgres_checkpointer(DATABASE_URL)
    _checkpointer.setup()
else:
    # Dev/test fallback -- fine for MOCK_MODE exploration, but a paused
    # interrupt() will NOT survive a process restart with this backend.
    _checkpointer = None

app = FastAPI(title="Automotive Multi-Agent Analytics")

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=False if ALLOWED_ORIGINS == ["*"] else True,
    allow_methods=["*"],
    allow_headers=["*"],
)

_graph_app = build_graph(checkpointer=_checkpointer)  # single compiled graph, reused
                             # across requests (stateless workers pattern from plan
                             # section 8: any request can hit this process; run
                             # isolation comes from thread_id, not process identity)

# In-memory index of run_ids this process has seen, purely so the frontend
# can render a run history list without needing a separate datastore.
# Lost on restart -- that's fine, /runs/{id} still works for any id you
# already have, backed by the real checkpointer.
_run_index: list[dict] = []


class AnalyzeRequest(BaseModel):
    request: str


class RunSummary(BaseModel):
    run_id: str
    request: str
    status: str  # "completed" | "pending_approval" | "error"


class AnalyzeResponse(BaseModel):
    run_id: str
    request: str
    report: str
    risk_findings: dict | None = None
    performance_findings: dict | None = None
    cost_findings: dict | None = None
    validation_notes: list = []
    confidence_scores: dict = {}
    errors: list = []
    approval_required: bool
    approval_payload: dict | None = None
    approval_status: dict | None = None


class ApprovalDecision(BaseModel):
    approved: bool
    approver: str
    reason: str = ""


def _initial_state(request: str) -> dict:
    return {
        "request": request,
        "task_spec": {},
        "raw_data_refs": {},
        "risk_findings": None,
        "performance_findings": None,
        "cost_findings": None,
        "validation_notes": [],
        "confidence_scores": {},
        "final_report": None,
        "report_artifacts": None,
        "approval_status": None,
        "messages": [],
        "errors": [],
    }


def _to_response(run_id: str, request: str, result: dict) -> AnalyzeResponse:
    interrupted = "__interrupt__" in result
    return AnalyzeResponse(
        run_id=run_id,
        request=request,
        report=result.get("final_report") or "",
        risk_findings=result.get("risk_findings"),
        performance_findings=result.get("performance_findings"),
        cost_findings=result.get("cost_findings"),
        validation_notes=result.get("validation_notes", []),
        confidence_scores=result.get("confidence_scores", {}),
        errors=result.get("errors", []),
        approval_required=interrupted,
        approval_payload=result["__interrupt__"][0].value if interrupted else None,
        approval_status=result.get("approval_status"),
    )


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/analyze", response_model=AnalyzeResponse)
def analyze(body: AnalyzeRequest):
    run_id = str(uuid.uuid4())
    config = {"configurable": {"thread_id": run_id}}
    try:
        result = _graph_app.invoke(_initial_state(body.request), config=config)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

    response = _to_response(run_id, body.request, result)
    status = "pending_approval" if response.approval_required else (
        "error" if response.errors else "completed"
    )
    _run_index.insert(0, {"run_id": run_id, "request": body.request, "status": status})
    return response


@app.post("/runs/{run_id}/approve", response_model=AnalyzeResponse)
def approve_run(run_id: str, decision: ApprovalDecision):
    """Resumes a run that paused at approval_gate. Requires DATABASE_URL
    (Postgres checkpointer) to actually persist across a restart -- with
    the InMemorySaver fallback this only works within the same process
    that issued the original /analyze call."""
    config = {"configurable": {"thread_id": run_id}}
    snapshot = _graph_app.get_state(config)
    if not snapshot.values:
        raise HTTPException(status_code=404, detail="run not found")
    if not snapshot.next:
        raise HTTPException(status_code=400, detail="run is not paused / nothing to approve")

    result = _graph_app.invoke(Command(resume=decision.model_dump()), config=config)
    response = _to_response(run_id, snapshot.values.get("request", ""), result)

    for entry in _run_index:
        if entry["run_id"] == run_id:
            entry["status"] = "error" if response.errors else "completed"
            break
    return response


@app.get("/runs", response_model=list[RunSummary])
def list_runs():
    """Run history for the frontend sidebar. In-memory only -- swap for a
    real `runs` table keyed by thread_id once this needs to survive a
    restart or be shared across workers."""
    return _run_index[:50]


@app.get("/runs/{run_id}", response_model=AnalyzeResponse)
def get_run_state(run_id: str):
    """Time-travel/audit endpoint -- reads back the last checkpoint for a
    thread_id. This only works because we compiled with a checkpointer."""
    config = {"configurable": {"thread_id": run_id}}
    snapshot = _graph_app.get_state(config)
    if not snapshot.values:
        raise HTTPException(status_code=404, detail="run not found")

    values = dict(snapshot.values)
    interrupted = bool(snapshot.next)
    response = _to_response(run_id, values.get("request", ""), values)
    if interrupted and snapshot.tasks and snapshot.tasks[0].interrupts:
        response.approval_required = True
        response.approval_payload = snapshot.tasks[0].interrupts[0].value
    return response
