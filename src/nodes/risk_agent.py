"""
Risk Analysis Agent.

KEY CONCEPT (interview point #7 - subgraph/ReAct agent pattern): each
specialist "agent" is really: (LLM + a bounded toolset + a forced output
schema), wrapped as a single callable node in the OUTER graph. Internally
create_react_agent runs its own loop (think -> call tool -> observe ->
think ... -> final structured answer) but the outer StateGraph doesn't
care about that loop; it just sees "risk_agent node in, RiskFindings out."
This is what makes agents composable -- you could swap this node's
internals for a LangGraph subgraph with its own multi-step reasoning
without touching graph.py at all.
"""
from src.state import VehicleDataState
from src.schemas import RiskFindings, Finding, Metric, Citation
from src.tools.sql_tools import query_warehouse, failure_rate_trend
from src.config import MOCK_MODE, get_llm

SYSTEM_PROMPT = """You are the Risk Analysis agent for an automotive OEM.
Analyze warranty claims for failure-rate spikes by component. Every metric
you report MUST include a citation (source table + query). Flag components
with rising claim trends as medium/high/critical severity. Return your
answer in the RiskFindings schema."""


def _run_mock(state: VehicleDataState) -> RiskFindings:
    """Deterministic path used in tests/CI: call the same tools a real
    agent would, then assemble a valid schema instance by hand. This tests
    the TOOL and DATA layer for real, without paying for/depending on an
    LLM call."""
    trend = failure_rate_trend.invoke({"component": "brake_pad"})
    monthly = trend["monthly"]
    counts = [m["claims"] for m in monthly]
    peak = max(counts, default=0)
    baseline = sorted(counts)[len(counts) // 2] if counts else 0  # median as baseline
    spike_months = [m for m in monthly if m["claims"] >= peak * 0.7]

    # A spike this far above baseline is exactly the kind of finding that
    # should stop for human sign-off before it reaches an exec report --
    # see nodes/approval_gate.py.
    if baseline > 0 and peak >= baseline * 4:
        severity = "critical"
    elif spike_months:
        severity = "high"
    else:
        severity = "low"

    finding = Finding(
        headline="Brake pad warranty claims spiked in Sep-Nov",
        severity=severity,
        metrics=[
            Metric(
                name="brake_pad_claims_peak_month",
                value=float(max((r["claims"] for r in monthly), default=0)),
                unit="claims",
                trend="up",
                citation=Citation(source="warranty_claims", query="failure_rate_trend(brake_pad)"),
            )
        ],
        narrative="Monthly claim counts for brake_pad show a sustained increase "
                   "relative to baseline months, concentrated in Q3-Q4.",
        confidence=0.82,
    )
    return RiskFindings(findings=[finding], components_flagged=["brake_pad"])


def risk_agent_node(state: VehicleDataState) -> dict:
    try:
        if MOCK_MODE:
            result = _run_mock(state)
        else:
            from langgraph.prebuilt import create_react_agent
            agent = create_react_agent(
                model=get_llm(),
                tools=[query_warehouse, failure_rate_trend],
                prompt=SYSTEM_PROMPT,
                response_format=RiskFindings,
            )
            out = agent.invoke({"messages": [{"role": "user", "content": state["request"]}]})
            result = out["structured_response"]

        return {
            "risk_findings": result.model_dump(),
            "messages": [{"node": "risk_agent", "event": "completed"}],
        }
    except Exception as e:
        return {"errors": [{"node": "risk_agent", "error": str(e)}]}
