"""
End-to-end tests running the COMPILED graph. These are the "does the
plumbing actually work" tests -- routing, parallel fan-out, fan-in merge,
checkpointing, resume. Slower than node tests, so keep this file small and
push detailed logic coverage into test_nodes.py.
"""
import os
os.environ["MOCK_MODE"] = "true"

from src.graph import build_graph
from langgraph.checkpoint.memory import InMemorySaver


def _initial_state(request: str) -> dict:
    return {
        "request": request, "task_spec": {}, "raw_data_refs": {},
        "risk_findings": None, "performance_findings": None, "cost_findings": None,
        "validation_notes": [], "confidence_scores": {},
        "final_report": None, "report_artifacts": None, "approval_status": None,
        "messages": [], "errors": [],
    }


def test_full_run_produces_report():
    app = build_graph()
    config = {"configurable": {"thread_id": "t1"}}
    result = app.invoke(_initial_state("risk and cost report for brake pads"), config=config)

    assert result["errors"] == []
    assert result["final_report"] is not None
    assert result["risk_findings"] is not None
    assert result["cost_findings"] is not None
    assert result["performance_findings"] is None  # correctly NOT routed


def test_conditional_fanout_runs_only_requested_agents():
    app = build_graph()
    config = {"configurable": {"thread_id": "t2"}}
    result = app.invoke(_initial_state("just a performance/OEE update please"), config=config)

    assert result["performance_findings"] is not None
    assert result["risk_findings"] is None
    assert result["cost_findings"] is None


def test_all_agents_run_for_broad_request():
    app = build_graph()
    config = {"configurable": {"thread_id": "t3"}}
    result = app.invoke(_initial_state("give me the full quarterly analytics update"), config=config)

    assert result["risk_findings"] is not None
    assert result["performance_findings"] is not None
    assert result["cost_findings"] is not None


def test_checkpointer_persists_state_for_thread():
    checkpointer = InMemorySaver()
    app = build_graph(checkpointer=checkpointer)
    config = {"configurable": {"thread_id": "t4"}}
    app.invoke(_initial_state("cost report"), config=config)

    snapshot = app.get_state(config)
    assert snapshot.values["final_report"] is not None
    # confirms a NEW graph instance sharing the same checkpointer + thread_id
    # can read back the completed run -- this is what /runs/{run_id} relies on
    app2 = build_graph(checkpointer=checkpointer)
    snapshot2 = app2.get_state(config)
    assert snapshot2.values["final_report"] == snapshot.values["final_report"]


def test_validation_notes_accumulate_not_overwrite():
    """Regression test for the Annotated[list, add] reducer -- if this ever
    regresses to plain overwrite, only the LAST agent's validation notes
    would survive instead of all of them."""
    app = build_graph()
    config = {"configurable": {"thread_id": "t5"}}
    result = app.invoke(_initial_state("full quarterly update"), config=config)

    agents_seen = {n["agent"] for n in result["validation_notes"]}
    assert agents_seen == {"risk", "performance", "cost"}
