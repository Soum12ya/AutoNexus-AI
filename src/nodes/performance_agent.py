from src.state import VehicleDataState
from src.schemas import PerformanceFindings, Finding, Metric, Citation
from src.tools.sql_tools import query_warehouse, plant_kpi_summary
from src.config import MOCK_MODE, get_llm

SYSTEM_PROMPT = """You are the Performance agent for an automotive OEM.
Analyze plant KPIs (OEE%, defects per vehicle) across plants and models.
Every metric must include a citation. Flag plants below 80% OEE as
below-target. Return your answer in the PerformanceFindings schema."""


def _run_mock(state: VehicleDataState) -> PerformanceFindings:
    rows = plant_kpi_summary.invoke({"model": None})
    below_target = [r["plant"] for r in rows if r["avg_oee"] < 80]

    finding = Finding(
        headline=f"{len(below_target)} plant(s) running below 80% OEE target",
        severity="medium" if below_target else "low",
        metrics=[
            Metric(
                name=f"{r['plant']}_avg_oee",
                value=round(r["avg_oee"], 1),
                unit="pct",
                trend="flat",
                citation=Citation(source="plant_kpis", query="plant_kpi_summary()"),
            ) for r in rows
        ],
        narrative="Average OEE was computed across all months and models per plant. "
                   "Plants below the 80% target are flagged for follow-up.",
        confidence=0.9,
    )
    return PerformanceFindings(findings=[finding], kpis_below_target=below_target)


def performance_agent_node(state: VehicleDataState) -> dict:
    try:
        if MOCK_MODE:
            result = _run_mock(state)
        else:
            from langgraph.prebuilt import create_react_agent
            agent = create_react_agent(
                model=get_llm(),
                tools=[query_warehouse, plant_kpi_summary],
                prompt=SYSTEM_PROMPT,
                response_format=PerformanceFindings,
            )
            out = agent.invoke({"messages": [{"role": "user", "content": state["request"]}]})
            result = out["structured_response"]

        return {
            "performance_findings": result.model_dump(),
            "messages": [{"node": "performance_agent", "event": "completed"}],
        }
    except Exception as e:
        return {"errors": [{"node": "performance_agent", "error": str(e)}]}
