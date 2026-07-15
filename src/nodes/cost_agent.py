from src.state import VehicleDataState
from src.schemas import CostFindings, Finding, Metric, Citation
from src.tools.sql_tools import query_warehouse, supplier_cost_trend
from src.config import MOCK_MODE, get_llm

SYSTEM_PROMPT = """You are the Cost Analysis agent for an automotive OEM.
Analyze supplier unit-cost trends. Every metric must include a citation.
Flag components with rising unit cost month-over-month as cost drivers.
Return your answer in the CostFindings schema."""


def _run_mock(state: VehicleDataState) -> CostFindings:
    rows = supplier_cost_trend.invoke({"component": "battery_module"})
    by_supplier = {}
    for r in rows:
        by_supplier.setdefault(r["supplier"], []).append(r["unit_cost_usd"])

    drivers = [s for s, costs in by_supplier.items() if len(costs) > 1 and costs[-1] > costs[0]]

    finding = Finding(
        headline="Battery module unit cost trending up across suppliers",
        severity="medium" if drivers else "low",
        metrics=[
            Metric(
                name=f"{s}_battery_module_cost_delta",
                value=round(costs[-1] - costs[0], 2),
                unit="usd",
                trend="up" if costs[-1] > costs[0] else "flat",
                citation=Citation(source="supplier_costs", query="supplier_cost_trend(battery_module)"),
            ) for s, costs in by_supplier.items()
        ],
        narrative="Month-over-month unit cost for battery_module was compared "
                   "start-of-year to end-of-year per supplier.",
        confidence=0.78,
    )
    return CostFindings(findings=[finding], cost_drivers=drivers)


def cost_agent_node(state: VehicleDataState) -> dict:
    try:
        if MOCK_MODE:
            result = _run_mock(state)
        else:
            from langgraph.prebuilt import create_react_agent
            agent = create_react_agent(
                model=get_llm(),
                tools=[query_warehouse, supplier_cost_trend],
                prompt=SYSTEM_PROMPT,
                response_format=CostFindings,
            )
            out = agent.invoke({"messages": [{"role": "user", "content": state["request"]}]})
            result = out["structured_response"]

        return {
            "cost_findings": result.model_dump(),
            "messages": [{"node": "cost_agent", "event": "completed"}],
        }
    except Exception as e:
        return {"errors": [{"node": "cost_agent", "error": str(e)}]}
