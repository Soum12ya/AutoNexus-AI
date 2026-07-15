"""
Synthesis / Report-Writer node.

Deliberately template-based, not another free-form LLM call -- we already
have structured, validated findings; turning them into prose via templates
is deterministic and cheap. (In the full system this node would still use
an LLM for the *narrative* exec-summary paragraph, but even then it's
constrained to rephrase already-validated findings, not invent new ones.)
"""
from src.state import VehicleDataState


def synthesis_node(state: VehicleDataState) -> dict:
    lines = ["# Executive Report\n"]
    lines.append(f"**Request:** {state['request']}\n")

    failed_checks = [n for n in state.get("validation_notes", []) if not n["passed"]]
    if failed_checks:
        lines.append(f"⚠️ **{len(failed_checks)} validation check(s) failed** — see appendix.\n")

    for key, label in [
        ("risk_findings", "Risk Analysis"),
        ("performance_findings", "Performance"),
        ("cost_findings", "Cost Analysis"),
    ]:
        payload = state.get(key)
        if not payload:
            continue
        lines.append(f"## {label}")
        for f in payload["findings"]:
            lines.append(f"- **[{f['severity'].upper()}]** {f['headline']} "
                         f"(confidence: {f['confidence']})")
            lines.append(f"  {f['narrative']}")
        lines.append("")

    scores = state.get("confidence_scores", {})
    if scores:
        lines.append("## Confidence Scores")
        for agent, score in scores.items():
            lines.append(f"- {agent}: {score}")

    report = "\n".join(lines)
    return {
        "final_report": report,
        "report_artifacts": [],
        "messages": [{"node": "synthesis", "event": "report generated"}],
    }
