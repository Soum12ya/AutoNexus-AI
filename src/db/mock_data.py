"""
Simulates the "curated analytics layer" mentioned in the plan (section 7).

In real life this would be dbt models materialized into Snowflake/BigQuery.
Here it's a SQLite file with three fact tables so the whole system is
runnable with zero external infra. Swapping this for real warehouse
connections later means changing ONLY src/db/connection.py -- nothing in
the agents or graph changes, because agents only ever call tools, never
touch SQL/connection details directly.
"""
import sqlite3
import random
import os
from datetime import date, timedelta

DB_PATH = os.path.join(os.path.dirname(__file__), "warehouse.db")

COMPONENTS = ["brake_pad", "battery_module", "turbo_actuator", "infotainment_unit", "door_latch"]
MODELS = ["Sedan-X", "SUV-Z", "Coupe-R"]
PLANTS = ["Plant_A", "Plant_B", "Plant_C"]
SUPPLIERS = ["SupplierAlpha", "SupplierBeta", "SupplierGamma"]


def build_warehouse(force: bool = False):
    if os.path.exists(DB_PATH) and not force:
        return DB_PATH
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)

    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    cur.execute("""CREATE TABLE warranty_claims (
        claim_id INTEGER PRIMARY KEY, vin TEXT, model TEXT, component TEXT,
        claim_date TEXT, cost_usd REAL, plant TEXT
    )""")
    cur.execute("""CREATE TABLE plant_kpis (
        id INTEGER PRIMARY KEY, plant TEXT, model TEXT, month TEXT,
        oee_pct REAL, defect_per_vehicle REAL
    )""")
    cur.execute("""CREATE TABLE supplier_costs (
        id INTEGER PRIMARY KEY, supplier TEXT, component TEXT, month TEXT,
        unit_cost_usd REAL
    )""")

    random.seed(42)
    start = date(2025, 1, 1)

    # Inject a deliberate anomaly: brake_pad claims spike in month 10-11
    claim_id = 0
    for i in range(2500):
        d = start + timedelta(days=random.randint(0, 400))
        component = random.choice(COMPONENTS)
        spike = component == "brake_pad" and 9 <= d.month <= 11
        if random.random() < (0.35 if spike else 0.06):
            claim_id += 1
            cur.execute(
                "INSERT INTO warranty_claims VALUES (?,?,?,?,?,?,?)",
                (claim_id, f"VIN{i:06d}", random.choice(MODELS), component,
                 d.isoformat(), round(random.uniform(80, 1400), 2), random.choice(PLANTS))
            )

    kid = 0
    for plant in PLANTS:
        for model in MODELS:
            for m in range(1, 13):
                kid += 1
                cur.execute(
                    "INSERT INTO plant_kpis VALUES (?,?,?,?,?,?)",
                    (kid, plant, model, f"2025-{m:02d}",
                     round(random.uniform(72, 95), 1), round(random.uniform(0.3, 2.1), 2))
                )

    sid = 0
    for supplier in SUPPLIERS:
        for component in COMPONENTS:
            base = random.uniform(15, 220)
            for m in range(1, 13):
                sid += 1
                drift = base * (1 + 0.01 * m if component == "battery_module" else 1)
                cur.execute(
                    "INSERT INTO supplier_costs VALUES (?,?,?,?,?)",
                    (sid, supplier, component, f"2025-{m:02d}", round(drift, 2))
                )

    conn.commit()
    conn.close()
    return DB_PATH


if __name__ == "__main__":
    path = build_warehouse(force=True)
    print(f"Built mock warehouse at {path}")
