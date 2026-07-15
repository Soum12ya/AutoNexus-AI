"""
LangChain @tool wrappers. These are what the LLM actually calls -- the LLM
never sees raw SQL execution, only these narrow, documented functions.

KEY CONCEPT (interview point #4): the docstring on a @tool IS the API
contract the LLM reads to decide when/how to call it. Treat it like you're
writing documentation for a very literal junior engineer -- vague
docstrings produce wrong tool calls.
"""
from langchain_core.tools import tool
from src.db.connection import execute_readonly


@tool
def query_warehouse(sql: str, tables: str = "warranty_claims,plant_kpis,supplier_costs") -> list[dict]:
    """Run a read-only SELECT query against the curated analytics warehouse.

    Available tables:
      - warranty_claims(claim_id, vin, model, component, claim_date, cost_usd, plant)
      - plant_kpis(plant, model, month, oee_pct, defect_per_vehicle)
      - supplier_costs(supplier, component, month, unit_cost_usd)

    Args:
        sql: A single SELECT statement. No INSERT/UPDATE/DELETE/DDL.
        tables: comma-separated allow-list (defaults to all three).
    """
    allowed = set(t.strip() for t in tables.split(","))
    return execute_readonly(sql, allowed_tables=allowed)


@tool
def failure_rate_trend(component: str) -> dict:
    """Compute monthly warranty claim count for a specific component, used
    to detect failure-rate spikes over time.

    Args:
        component: one of brake_pad, battery_module, turbo_actuator,
            infotainment_unit, door_latch.
    """
    rows = execute_readonly(
        f"SELECT strftime('%Y-%m', claim_date) as month, COUNT(*) as claims, "
        f"SUM(cost_usd) as total_cost "
        f"FROM warranty_claims WHERE component = '{component}' "
        f"GROUP BY month ORDER BY month",
        allowed_tables={"warranty_claims"},
    )
    return {"component": component, "monthly": rows}


@tool
def plant_kpi_summary(model: str | None = None) -> list[dict]:
    """Get average OEE% and defects-per-vehicle per plant, optionally
    filtered to one vehicle model.

    Args:
        model: vehicle model name to filter to, or None for all models.
    """
    where = f"WHERE model = '{model}'" if model else ""
    return execute_readonly(
        f"SELECT plant, AVG(oee_pct) as avg_oee, AVG(defect_per_vehicle) as avg_dpv "
        f"FROM plant_kpis {where} GROUP BY plant",
        allowed_tables={"plant_kpis"},
    )


@tool
def supplier_cost_trend(component: str) -> list[dict]:
    """Get month-over-month unit cost per supplier for a given component,
    used to spot cost drift or supplier price variance.

    Args:
        component: component name, e.g. battery_module.
    """
    return execute_readonly(
        f"SELECT supplier, month, unit_cost_usd FROM supplier_costs "
        f"WHERE component = '{component}' ORDER BY supplier, month",
        allowed_tables={"supplier_costs"},
    )
