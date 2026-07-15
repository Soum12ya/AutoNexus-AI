"""
Delivery node -- terminal node of the graph. In production this pushes to
email/Slack/dashboard/S3. Here it just marks the run complete in the
message trail so tests can assert the graph reached the end.

Respects the human-in-the-loop decision: if approval_gate ran and was
REJECTED, delivery must not fire -- the report stays sitting in the
checkpointed state for audit, but nothing goes out to stakeholders.
"""
from src.state import VehicleDataState


def delivery_node(state: VehicleDataState) -> dict:
    approval = state.get("approval_status")
    if approval and approval.get("required") and not approval.get("approved"):
        return {
            "messages": [{"node": "delivery", "event": "BLOCKED: rejected by human reviewer"}],
        }
    return {
        "messages": [{"node": "delivery", "event": "report delivered"}],
    }
