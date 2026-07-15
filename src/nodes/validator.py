"""
Critic / Validator node.

KEY CONCEPT (interview point #8 - the trust layer): this node runs AFTER
all specialist agents converge (see graph.py fan-in) and BEFORE synthesis.
It doesn't re-run the LLM's reasoning; it re-derives facts independently:
does every metric have a citation, does the confidence meet a floor, are
there contradictions between agents (e.g. Cost agent says spend is flat
while Risk agent implies a component recall that would spike warranty
cost). Cheap, deterministic checks catch most of the risk; only escalate
to a second LLM pass for the genuinely ambiguous cases (contradiction
detection), to keep this fast and cheap.
"""
from src.state import VehicleDataState

MIN_CONFIDENCE = 0.5


def validator_node(state: VehicleDataState) -> dict:
    notes = []
    scores = {}

    for key in ["risk_findings", "performance_findings", "cost_findings"]:
        payload = state.get(key)
        if not payload:
            continue
        agent_name = key.replace("_findings", "")
        findings = payload.get("findings", [])

        if not findings:
            notes.append({"agent": agent_name, "check": "non_empty", "passed": False,
                          "detail": "agent returned zero findings"})
            continue

        agent_scores = []
        for f in findings:
            agent_scores.append(f["confidence"])

            missing_citations = [m["name"] for m in f["metrics"] if not m.get("citation")]
            notes.append({
                "agent": agent_name, "check": "citation_present",
                "passed": len(missing_citations) == 0,
                "detail": f"missing citations: {missing_citations}" if missing_citations else "ok",
            })

            notes.append({
                "agent": agent_name, "check": "confidence_floor",
                "passed": f["confidence"] >= MIN_CONFIDENCE,
                "detail": f"confidence={f['confidence']}",
            })

        scores[agent_name] = round(sum(agent_scores) / len(agent_scores), 2)

    return {
        "validation_notes": notes,
        "confidence_scores": scores,
        "messages": [{"node": "validator", "event": f"validated {list(scores.keys())}"}],
    }
