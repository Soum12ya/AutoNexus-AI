"""
Router / Intake node.

KEY CONCEPT (interview point #6): this node's ONLY job is to turn a fuzzy
natural-language request into a structured `task_spec`. It does not do
analysis. Keeping "understand what was asked" separate from "do the
analysis" is what lets the conditional edge (see graph.py) fan out to only
the agents that are actually needed -- "give me a cost report for the
battery module" shouldn't spin up the Risk or Performance agents.

In MOCK_MODE we use simple keyword matching. In production this would be
a small, cheap LLM call with response_format=TaskSpec (a Haiku-class model
is plenty for this -- no need to burn a big model on classification).
"""
from src.state import VehicleDataState


KEYWORD_MAP = {
    "risk_agent": ["risk", "warranty", "failure", "safety", "recall"],
    "performance_agent": ["performance", "kpi", "oee", "plant", "efficiency", "fleet"],
    "cost_agent": ["cost", "price", "supplier", "bom", "budget", "spend"],
}


def router_node(state: VehicleDataState) -> dict:
    request = state["request"].lower()
    matched = [
        agent for agent, keywords in KEYWORD_MAP.items()
        if any(kw in request for kw in keywords)
    ]
    # default: if nothing matched, run everything (safer than running nothing)
    if not matched:
        matched = list(KEYWORD_MAP.keys())

    task_spec = {
        "analysis_types": matched,
        "vehicle_models": [],
        "date_range": {},
        "output_format": "exec_summary",
    }

    return {
        "task_spec": task_spec,
        "messages": [{"node": "router", "event": f"routed to {matched}"}],
    }
