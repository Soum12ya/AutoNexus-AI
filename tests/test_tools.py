"""
Unit tests for the tool/data layer -- the part that's NOT an LLM call, so
it should be tested exhaustively and fast. This is also usually the first
thing an interviewer will probe: "how do you make sure a prompt-injected
or hallucinated SQL string can't do damage?"
"""
import pytest
from src.db.connection import execute_readonly, UnsafeQueryError
from src.tools.sql_tools import failure_rate_trend, plant_kpi_summary, supplier_cost_trend


def test_select_query_succeeds():
    rows = execute_readonly("SELECT * FROM warranty_claims")
    assert isinstance(rows, list)
    assert len(rows) > 0


def test_rejects_non_select():
    with pytest.raises(UnsafeQueryError):
        execute_readonly("DELETE FROM warranty_claims")


def test_rejects_ddl():
    for stmt in ["DROP TABLE warranty_claims", "ALTER TABLE warranty_claims ADD x TEXT"]:
        with pytest.raises(UnsafeQueryError):
            execute_readonly(stmt)


def test_rejects_disallowed_table():
    with pytest.raises(UnsafeQueryError):
        execute_readonly("SELECT * FROM warranty_claims", allowed_tables={"plant_kpis"})


def test_row_limit_enforced():
    rows = execute_readonly("SELECT * FROM warranty_claims")
    assert len(rows) <= 500


def test_failure_rate_trend_returns_brake_pad_spike():
    result = failure_rate_trend.invoke({"component": "brake_pad"})
    assert result["component"] == "brake_pad"
    claims_by_month = {m["month"]: m["claims"] for m in result["monthly"]}
    # the injected anomaly: Sep-Nov should be the highest-claim months
    peak = max(claims_by_month, key=claims_by_month.get)
    assert peak.split("-")[1] in ("09", "10", "11")


def test_plant_kpi_summary_shape():
    rows = plant_kpi_summary.invoke({"model": None})
    assert len(rows) == 3  # 3 plants
    for r in rows:
        assert "avg_oee" in r and "avg_dpv" in r


def test_supplier_cost_trend_returns_all_suppliers():
    rows = supplier_cost_trend.invoke({"component": "battery_module"})
    suppliers = {r["supplier"] for r in rows}
    assert suppliers == {"SupplierAlpha", "SupplierBeta", "SupplierGamma"}
