"""
Tests for the human-in-the-loop interrupt gate.

The InMemorySaver tests prove the interrupt/resume MECHANISM works.
The Postgres test (skipped automatically if no DB reachable) proves the
thing that actually matters in production: a paused run survives being
picked up by a completely different graph/process instance -- exactly
what happens when request N hits worker A and the approval resume hits
worker B, or the process restarts between pause and approval.
"""
import os
import pytest
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

from src.graph import build_graph
from src.nodes.approval_gate import needs_approval


def _initial_state(request: str) -> dict:
    return {
        "request": request, "task_spec": {}, "raw_data_refs": {},
        "risk_findings": None, "performance_findings": None, "cost_findings": None,
        "validation_notes": [], "confidence_scores": {},
        "final_report": None, "report_artifacts": None, "approval_status": None,
        "messages": [], "errors": [],
    }


def test_needs_approval_true_for_critical():
    state = _initial_state("x")
    state["risk_findings"] = {"findings": [{"severity": "critical", "headline": "h",
                                             "confidence": 0.9, "narrative": "n", "metrics": []}]}
    assert needs_approval(state) is True


def test_needs_approval_false_when_no_critical():
    state = _initial_state("x")
    state["risk_findings"] = {"findings": [{"severity": "high", "headline": "h",
                                             "confidence": 0.9, "narrative": "n", "metrics": []}]}
    assert needs_approval(state) is False


def test_graph_pauses_on_critical_finding_inmemory():
    """brake_pad's mock data has an injected 4x spike -> mock risk agent
    marks it critical -> graph should pause before delivery."""
    app = build_graph(checkpointer=InMemorySaver())
    config = {"configurable": {"thread_id": "approval-1"}}
    result = app.invoke(_initial_state("risk report on brake pads"), config=config)

    assert "__interrupt__" in result
    # synthesis runs BEFORE the gate, so the report already exists in state --
    # it's DELIVERY that's blocked pending approval, not report generation.
    assert result.get("final_report") is not None
    snapshot = app.get_state(config)
    assert snapshot.next == ("approval_gate",)


def test_graph_resumes_and_delivers_on_approval():
    checkpointer = InMemorySaver()
    app = build_graph(checkpointer=checkpointer)
    config = {"configurable": {"thread_id": "approval-2"}}
    app.invoke(_initial_state("risk report on brake pads"), config=config)

    result = app.invoke(Command(resume={"approved": True, "approver": "sme@oem.com"}), config=config)

    assert result["approval_status"]["approved"] is True
    delivered = [m for m in result["messages"] if m["node"] == "delivery"]
    assert delivered and "delivered" in delivered[0]["event"]


def test_graph_blocks_delivery_on_rejection():
    checkpointer = InMemorySaver()
    app = build_graph(checkpointer=checkpointer)
    config = {"configurable": {"thread_id": "approval-3"}}
    app.invoke(_initial_state("risk report on brake pads"), config=config)

    result = app.invoke(
        Command(resume={"approved": False, "approver": "sme@oem.com", "reason": "insufficient evidence"}),
        config=config,
    )

    assert result["approval_status"]["approved"] is False
    delivered = [m for m in result["messages"] if m["node"] == "delivery"]
    assert delivered and "BLOCKED" in delivered[0]["event"]


def test_non_critical_request_skips_gate_entirely():
    app = build_graph(checkpointer=InMemorySaver())
    config = {"configurable": {"thread_id": "approval-4"}}
    result = app.invoke(_initial_state("cost report for battery module"), config=config)

    assert "__interrupt__" not in result
    assert result["approval_status"] is None
    delivered = [m for m in result["messages"] if m["node"] == "delivery"]
    assert delivered and delivered[0]["event"] == "report delivered"


@pytest.mark.skipif(
    not os.environ.get("TEST_DATABASE_URL"),
    reason="set TEST_DATABASE_URL to run the real-Postgres persistence test",
)
def test_paused_run_survives_new_process_via_postgres():
    """The test that actually matters: a brand-new graph/checkpointer
    instance (simulating a restarted worker) can resume a run paused by a
    completely different instance."""
    from src.graph import build_postgres_checkpointer
    import uuid

    conn_string = os.environ["TEST_DATABASE_URL"]
    thread_id = f"pg-approval-{uuid.uuid4()}"

    cp1 = build_postgres_checkpointer(conn_string)
    cp1.setup()
    app1 = build_graph(checkpointer=cp1)
    config = {"configurable": {"thread_id": thread_id}}
    result1 = app1.invoke(_initial_state("risk report on brake pads"), config=config)
    assert "__interrupt__" in result1

    # Simulate a totally separate process/worker picking up the resume.
    cp2 = build_postgres_checkpointer(conn_string)
    app2 = build_graph(checkpointer=cp2)
    result2 = app2.invoke(Command(resume={"approved": True, "approver": "sme@oem.com"}), config=config)

    assert result2["approval_status"]["approved"] is True
    assert result2["final_report"] is not None
