"""
Human-in-the-loop approval gate.

KEY CONCEPT (interview point #12 - dynamic interrupt()): this is what plan
section 9 calls the "human-in-the-loop gate for high-stakes outputs."
LangGraph's `interrupt(value)` does something specific: it PAUSES the graph
mid-node, persists the current state to the checkpointer, and returns
control to the caller with the interrupt payload. The graph is now
literally suspended -- the Python process can restart, the request can
come back hours later, and as long as you resume with the same
`thread_id` and a `Command(resume=...)`, execution continues from exactly
that point. This only works because we have a real checkpointer (Postgres
in this file's tests) -- InMemorySaver loses the paused state on restart.

This is fundamentally different from a static approval webhook: no polling,
no separate "pending approvals" table to keep in sync with the run --the
run's own persisted state IS the pending-approval record.

Trigger condition: any specialist finding has severity == "critical".
That's a deliberately narrow bar -- most reports never touch this node
and flow straight through. Only the findings that could plausibly trigger
a recall or safety action stop for a human.
"""
from langgraph.types import interrupt
from src.state import VehicleDataState


def needs_approval(state: VehicleDataState) -> bool:
    for key in ["risk_findings", "performance_findings", "cost_findings"]:
        payload = state.get(key)
        if not payload:
            continue
        for f in payload.get("findings", []):
            if f.get("severity") == "critical":
                return True
    return False


def approval_gate_node(state: VehicleDataState) -> dict:
    critical_headlines = []
    for key in ["risk_findings", "performance_findings", "cost_findings"]:
        payload = state.get(key)
        if not payload:
            continue
        critical_headlines += [
            f["headline"] for f in payload.get("findings", []) if f["severity"] == "critical"
        ]

    # Execution genuinely pauses HERE until resumed with Command(resume=...).
    decision = interrupt({
        "type": "approval_required",
        "reason": "One or more CRITICAL-severity findings require human sign-off before delivery.",
        "critical_findings": critical_headlines,
        "expected_resume_payload": {"approved": "bool", "approver": "str", "reason": "str (optional)"},
    })

    return {
        "approval_status": {
            "required": True,
            "approved": bool(decision.get("approved", False)),
            "approver": decision.get("approver", "unknown"),
            "reason": decision.get("reason", ""),
        },
        "messages": [{"node": "approval_gate", "event": f"decision={decision.get('approved')}"}],
    }
