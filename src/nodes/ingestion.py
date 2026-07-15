"""
Data Ingestion node.

In this skeleton the warehouse is already "curated" (mock_data.py), so this
node's job shrinks to: record what data window is in scope, so downstream
agents and the audit trail know exactly what was queried. In the real
system (see plan section 7) this is where materializing the star schema /
triggering dbt / refreshing the vector index would happen.
"""
from src.state import VehicleDataState
from src.db.mock_data import build_warehouse


def ingestion_node(state: VehicleDataState) -> dict:
    path = build_warehouse()  # idempotent - builds once, reused after
    return {
        "raw_data_refs": {
            "warehouse": path,
            "tables": ["warranty_claims", "plant_kpis", "supplier_costs"],
        },
        "messages": [{"node": "ingestion", "event": "warehouse ready"}],
    }
