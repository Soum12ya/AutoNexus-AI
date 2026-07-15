"""
Shared state object that flows through every node in the graph.

KEY CONCEPT (interview point #1): LangGraph doesn't pass messages between
agents like a chat thread. It passes ONE shared, typed dict through a graph
of nodes. Every node reads the keys it needs and returns a PARTIAL dict of
the keys it wants to update. LangGraph merges that partial dict into the
running state using the reducer you declared for each key.

Two kinds of keys:
  - Plain keys (e.g. `final_report: str`)   -> last write wins (overwrite)
  - Annotated[list, add] keys                -> LangGraph APPENDS instead of
                                                 overwriting. Critical for
                                                 anything multiple nodes
                                                 write to (messages, errors,
                                                 validation notes) or you'd
                                                 lose data when parallel
                                                 branches merge back.
"""
from __future__ import annotations
from typing import TypedDict, Annotated, Optional, Any
from operator import add


class TaskSpec(TypedDict, total=False):
    analysis_types: list[str]      # e.g. ["risk_agent", "cost_agent"]
    vehicle_models: list[str]
    date_range: dict               # {"start": "...", "end": "..."}
    output_format: str             # "exec_summary" | "detailed"


class VehicleDataState(TypedDict):
    # --- request context ---
    request: str
    task_spec: TaskSpec

    # --- shared data pointers (NEVER raw dataframes, see note below) ---
    raw_data_refs: dict

    # --- specialist agent outputs (namespaced, no collisions) ---
    risk_findings: Optional[dict]
    performance_findings: Optional[dict]
    cost_findings: Optional[dict]

    # --- validation layer ---
    validation_notes: Annotated[list[dict], add]
    confidence_scores: dict

    # --- final output ---
    final_report: Optional[str]
    report_artifacts: Optional[list]

    # --- human-in-the-loop ---
    approval_status: Optional[dict]   # {"required": bool, "approved": bool, "approver": str, "reason": str}

    # --- control / audit trail ---
    messages: Annotated[list[dict], add]
    errors: Annotated[list[dict], add]


# WHY refs, not raw data:
# State gets serialized to the checkpointer (Postgres/SQLite) after every
# node. A pandas DataFrame with 2M telemetry rows either breaks
# serialization or bloats every checkpoint. Instead we pass a reference
# ({"table": "warranty_claims", "query": "...", "row_count": 4213}) and let
# each tool re-fetch from the curated warehouse when it actually needs rows.
# This is also what makes the state auditable: you can look at a checkpoint
# from 3 weeks ago and see exactly what query produced a number.
