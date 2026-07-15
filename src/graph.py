"""
Graph assembly.

KEY CONCEPT (interview point #9 - conditional fan-out/fan-in): route_to_agents
returns a LIST of node names. When a conditional edge's routing function
returns a list, LangGraph runs ALL of them as parallel branches (a
"Send"-style fan-out under the hood). They each get their own copy of the
state to read, and when they write back, LangGraph merges their partial
updates using the reducers declared in state.py. Because risk/performance/
cost findings are separate KEYS (not the same key), there's no merge
conflict even though 3 nodes may finish at different times and write
"simultaneously."

All three specialist agents point at the SAME next node ("validator") --
that's the fan-in. LangGraph waits for every branch that was launched to
finish before validator runs (a superstep barrier), so validator always
sees a consistent, complete state.

KEY CONCEPT (interview point #10 - checkpointing): compiling with a
checkpointer means every node's output is persisted as a "checkpoint" for
that thread_id. Benefits: (a) resume a run that crashed mid-way instead of
re-running from scratch, (b) time-travel/audit -- inspect exactly what
state existed after any given node ran, (c) human-in-the-loop -- pause
before a node (e.g. delivery of a recall recommendation) via
interrupt_before and resume only after a human approves.
"""
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import InMemorySaver

from src.state import VehicleDataState
from src.nodes.approval_gate import needs_approval
from src.nodes.router import router_node
from src.nodes.ingestion import ingestion_node
from src.nodes.risk_agent import risk_agent_node
from src.nodes.performance_agent import performance_agent_node
from src.nodes.cost_agent import cost_agent_node
from src.nodes.validator import validator_node
from src.nodes.synthesis import synthesis_node
from src.nodes.approval_gate import approval_gate_node, needs_approval
from src.nodes.delivery import delivery_node

SPECIALIST_AGENTS = ["risk_agent", "performance_agent", "cost_agent"]


def route_to_agents(state: VehicleDataState) -> list[str]:
    scope = state["task_spec"]["analysis_types"]
    selected = [a for a in SPECIALIST_AGENTS if a in scope]
    return selected or SPECIALIST_AGENTS  # never fan out to nothing


def route_after_synthesis(state: VehicleDataState) -> str:
    # Most runs skip straight to delivery. Only findings severe enough to
    # plausibly warrant a recall/safety action stop for a human -- see
    # nodes/approval_gate.py for the full rationale.
    return "approval_gate" if needs_approval(state) else "delivery"


def build_graph(checkpointer=None):
    graph = StateGraph(VehicleDataState)

    graph.add_node("router", router_node)
    graph.add_node("ingestion", ingestion_node)
    graph.add_node("risk_agent", risk_agent_node)
    graph.add_node("performance_agent", performance_agent_node)
    graph.add_node("cost_agent", cost_agent_node)
    graph.add_node("validator", validator_node)
    graph.add_node("synthesis", synthesis_node)
    graph.add_node("approval_gate", approval_gate_node)
    graph.add_node("delivery", delivery_node)

    graph.add_edge(START, "router")
    graph.add_edge("router", "ingestion")

    graph.add_conditional_edges("ingestion", route_to_agents, SPECIALIST_AGENTS)

    for agent in SPECIALIST_AGENTS:
        graph.add_edge(agent, "validator")

    graph.add_edge("validator", "synthesis")
    graph.add_conditional_edges("synthesis", route_after_synthesis, ["approval_gate", "delivery"])
    graph.add_edge("approval_gate", "delivery")
    graph.add_edge("delivery", END)

    cp = checkpointer if checkpointer is not None else InMemorySaver()
    return graph.compile(checkpointer=cp)


def build_postgres_checkpointer(conn_string: str):
    """Returns a ready-to-use PostgresSaver backed by a long-lived
    connection (appropriate for a long-lived process like a FastAPI app --
    don't open/close a connection per request).

    `PostgresSaver.from_conn_string()` is a `@contextmanager` that closes
    its connection on `__exit__`, which makes it awkward to hold open for
    the app's lifetime. Instead we open the psycopg connection ourselves
    and hand it to the PostgresSaver constructor directly.

    Caller must call `.setup()` once (idempotent, creates the checkpoint
    tables) before first use -- see the "Running with real persistence"
    section of README.md, or src/api/main.py where this is called on
    startup when DATABASE_URL is set."""
    from langgraph.checkpoint.postgres import PostgresSaver
    from psycopg import Connection
    from psycopg.rows import dict_row

    conn = Connection.connect(conn_string, autocommit=True, prepare_threshold=0, row_factory=dict_row)
    return PostgresSaver(conn)


# NOTE on production checkpointer swap:
#   from langgraph.checkpoint.postgres import PostgresSaver
#   with PostgresSaver.from_conn_string(DB_URI) as cp:
#       cp.setup()
#       app = build_graph(checkpointer=cp)
# InMemorySaver above is fine for local dev/tests but loses state on
# process restart -- never use it in production.
