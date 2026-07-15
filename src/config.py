"""
Central config. The one flag that matters for learning/testing this repo:

MOCK_MODE=true  -> no Anthropic API calls at all. Agent nodes call their
                    tools directly and hand-assemble a valid Pydantic
                    object. This is what tests and CI use.
MOCK_MODE=false -> real ChatAnthropic + create_react_agent tool-calling
                    loop. This is what you'd run in production, with
                    ANTHROPIC_API_KEY set.

KEY CONCEPT (interview point #5 - testability): a multi-agent system where
every test hits a real LLM is slow, flaky, and expensive to run in CI.
The fix is the same one you'd use for any external dependency: put an
interface (here, "agent node function") between the graph and the LLM
call, and swap the implementation in tests. You are NOT testing "does
Claude give good analysis" in unit tests -- that's a separate eval
problem. You're testing "does the graph route correctly / does state
merge correctly / does the validator catch a bad number."
"""
import os

MOCK_MODE = os.environ.get("MOCK_MODE", "true").lower() == "true"
ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY", "")
MODEL_NAME = os.environ.get("MODEL_NAME", "claude-sonnet-5")

if not MOCK_MODE and not ANTHROPIC_API_KEY:
    raise RuntimeError(
        "MOCK_MODE=false requires ANTHROPIC_API_KEY to be set."
    )


def get_llm():
    """Lazy import so MOCK_MODE runs (including CI) never require
    langchain_anthropic to actually authenticate."""
    from langchain_anthropic import ChatAnthropic
    return ChatAnthropic(model=MODEL_NAME, api_key=ANTHROPIC_API_KEY, temperature=0)
