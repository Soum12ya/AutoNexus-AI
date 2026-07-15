"""
Single choke point for all DB access. Agents never open a connection
themselves -- they call execute_readonly() through a @tool wrapper.

KEY CONCEPT (interview point #3 - tool sandboxing): the allow-list here is
what the plan calls a "safety boundary." An LLM-generated SQL string is
untrusted input. We don't trust the model to only SELECT from the right
tables -- we enforce it in code: reject non-SELECT statements, reject
table names outside the allow-list, cap row count.
"""
import sqlite3
import re
from .mock_data import build_warehouse, DB_PATH

ALLOWED_TABLES = {"warranty_claims", "plant_kpis", "supplier_costs"}
MAX_ROWS = 500


class UnsafeQueryError(Exception):
    pass


def execute_readonly(sql: str, allowed_tables: set[str] | None = None) -> list[dict]:
    allowed = allowed_tables or ALLOWED_TABLES
    stripped = sql.strip().rstrip(";")

    if not stripped.lower().startswith("select"):
        raise UnsafeQueryError("Only SELECT statements are permitted.")

    for forbidden in ("insert", "update", "delete", "drop", "alter", "attach", "pragma"):
        if re.search(rf"\b{forbidden}\b", stripped, re.IGNORECASE):
            raise UnsafeQueryError(f"Forbidden keyword detected: {forbidden}")

    referenced = set(re.findall(r"from\s+(\w+)|join\s+(\w+)", stripped, re.IGNORECASE))
    referenced = {t for pair in referenced for t in pair if t}
    if not referenced.issubset(allowed):
        raise UnsafeQueryError(f"Query references disallowed table(s): {referenced - allowed}")

    build_warehouse()  # no-op if already built
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        cur = conn.execute(f"{stripped} LIMIT {MAX_ROWS}")
        rows = [dict(r) for r in cur.fetchall()]
        return rows
    finally:
        conn.close()
