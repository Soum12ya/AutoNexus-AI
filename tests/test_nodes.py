"""
Node-level tests. Each node is a pure-ish function: (state) -> partial
state dict. That's what makes them trivially unit-testable in isolation --
no graph needed, no LLM needed (MOCK_MODE).
"""
import os
os.environ["MOCK_MODE"] = "true"

from src.nodes.router import router_node
from src.nodes.ingestion import ingestion_node
from src.nodes.risk_agent import risk_agent_node
from src.nodes.performance_agent import performance_agent_node
from src.nodes.cost_agent import cost_agent_node
from src.nodes.validator import validator_node
from src.nodes.synthesis import synthesis_node
from src.schemas import RiskFindings


def make_state(**overrides):
    base = {
        "request": "risk report on brake pads",
        "task_spec": {}, "raw_data_refs": {},
        "risk_findings": None, "performance_findings": None, "cost_findings": None,
        "validation_notes": [], "confidence_scores": {},
        "final_report": None, "report_artifacts": None, "approval_status": None,
        "messages": [], "errors": [],
    }
    base.update(overrides)
    return base


def test_router_matches_risk_keywords():
    out = router_node(make_state(request="I need a warranty risk report"))
    assert out["task_spec"]["analysis_types"] == ["risk_agent"]


def test_router_matches_multiple():
    out = router_node(make_state(request="cost and performance report for Plant_A"))
    assert set(out["task_spec"]["analysis_types"]) == {"cost_agent", "performance_agent"}


def test_router_defaults_to_all_when_unmatched():
    out = router_node(make_state(request="tell me about the fleet"))
    # "fleet" matches performance keyword, but test a truly generic ask:
    out2 = router_node(make_state(request="give me the quarterly update"))
    assert len(out2["task_spec"]["analysis_types"]) == 3


def test_ingestion_sets_refs():
    out = ingestion_node(make_state())
    assert "warehouse" in out["raw_data_refs"]
    assert set(out["raw_data_refs"]["tables"]) == {"warranty_claims", "plant_kpis", "supplier_costs"}


def test_risk_agent_produces_valid_schema():
    out = risk_agent_node(make_state())
    assert "risk_findings" in out
    # round-trip through the Pydantic schema to prove it's valid, not just a dict
    validated = RiskFindings(**out["risk_findings"])
    assert validated.findings[0].confidence <= 1.0
    assert "brake_pad" in validated.components_flagged


def test_performance_agent_flags_below_target_plants():
    out = performance_agent_node(make_state())
    assert "performance_findings" in out


def test_cost_agent_flags_rising_suppliers():
    out = cost_agent_node(make_state())
    assert "cost_findings" in out
    assert out["cost_findings"]["cost_drivers"]  # battery_module has an injected upward drift


def test_validator_flags_missing_citation():
    bad_state = make_state(risk_findings={
        "findings": [{
            "headline": "x", "severity": "low", "confidence": 0.9,
            "narrative": "n",
            "metrics": [{"name": "m", "value": 1, "unit": "u", "citation": None}],
        }],
        "components_flagged": [],
    })
    out = validator_node(bad_state)
    citation_checks = [n for n in out["validation_notes"] if n["check"] == "citation_present"]
    assert any(not c["passed"] for c in citation_checks)


def test_validator_flags_low_confidence():
    low_conf_state = make_state(risk_findings={
        "findings": [{
            "headline": "x", "severity": "low", "confidence": 0.1,
            "narrative": "n", "metrics": [],
        }],
        "components_flagged": [],
    })
    out = validator_node(low_conf_state)
    conf_checks = [n for n in out["validation_notes"] if n["check"] == "confidence_floor"]
    assert any(not c["passed"] for c in conf_checks)


def test_synthesis_produces_markdown_report():
    risk_out = risk_agent_node(make_state())
    state = make_state(risk_findings=risk_out["risk_findings"])
    out = synthesis_node(state)
    assert "# Executive Report" in out["final_report"]
    assert "Risk Analysis" in out["final_report"]
