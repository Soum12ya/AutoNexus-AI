"""
Structured output contracts for every specialist agent.

KEY CONCEPT (interview point #2): "structured output" means the LLM is
FORCED (via tool-calling / response_format) to return JSON matching this
schema, not free-form prose. Why this matters for a production system:

  1. The Validator agent can programmatically check `.value` against
     `.source_query` by re-running the query -- you cannot re-run "I
     estimate around 3.2%".
  2. The Report-Writer can insert numbers into templates without an LLM
     call parsing prose to find them.
  3. Pydantic validation fails loudly (raises) if the LLM returns garbage
     (wrong type, missing citation) instead of silently shipping a bad
     number into an executive report.
"""
from __future__ import annotations
from pydantic import BaseModel, Field
from typing import Literal


class Citation(BaseModel):
    """Every number must say where it came from. Non-negotiable in this
    domain -- a report that influences a recall decision must be traceable
    back to a query."""
    source: str = Field(..., description="table/query/tool that produced this")
    query: str | None = Field(None, description="exact query or tool call used")


class Metric(BaseModel):
    name: str
    value: float
    unit: str
    trend: Literal["up", "down", "flat"] | None = None
    citation: Citation


class Finding(BaseModel):
    headline: str = Field(..., description="one-sentence takeaway")
    severity: Literal["low", "medium", "high", "critical"]
    metrics: list[Metric]
    narrative: str = Field(..., description="2-4 sentence explanation")
    confidence: float = Field(..., ge=0.0, le=1.0)


class RiskFindings(BaseModel):
    findings: list[Finding]
    components_flagged: list[str] = Field(default_factory=list)


class PerformanceFindings(BaseModel):
    findings: list[Finding]
    kpis_below_target: list[str] = Field(default_factory=list)


class CostFindings(BaseModel):
    findings: list[Finding]
    cost_drivers: list[str] = Field(default_factory=list)


class ValidationNote(BaseModel):
    agent: str
    check: str
    passed: bool
    detail: str
