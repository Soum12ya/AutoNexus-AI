"""
Load test for the /analyze endpoint.

KEY CONCEPT (interview point #11 - what "scalable" actually means here):
running this against MOCK_MODE tells you about the FastAPI + graph
plumbing overhead (routing, state merging, checkpoint writes) -- useful
for catching accidental serialization bottlenecks or a checkpointer that
doesn't scale. It does NOT tell you about LLM latency, which will
dominate in production (each specialist agent is a real Claude call, so
p50 latency in prod is bounded by the slowest parallel branch's LLM
round-trip, not by this app code).

Run:
    MOCK_MODE=true uvicorn src.api.main:app --port 8000 &
    locust -f load_test/locustfile.py --host http://localhost:8000 \
           --users 50 --spawn-rate 5 --run-time 1m --headless

What to look at afterwards:
    - p95/p99 latency of /analyze -- flags state-merge or checkpoint
      overhead that would compound under real LLM latency
    - failure rate under concurrent load -- flags shared-state bugs (e.g.
      a module-level dict instead of thread_id-scoped state)
    - throughput ceiling -- tells you how many uvicorn workers / pods
      you need for a given target report-per-minute SLA
"""
import random
from locust import HttpUser, task, between

REQUESTS = [
    "risk report on brake pads",
    "cost analysis for battery module suppliers",
    "performance and OEE update for all plants",
    "full quarterly analytics update",
    "warranty claim trend for turbo actuator",
    "supplier price variance report",
]


class AnalyticsUser(HttpUser):
    wait_time = between(0.5, 2.0)

    @task(5)
    def analyze(self):
        payload = {"request": random.choice(REQUESTS)}
        with self.client.post("/analyze", json=payload, catch_response=True) as resp:
            if resp.status_code != 200:
                resp.failure(f"status {resp.status_code}")
                return
            data = resp.json()
            if data.get("errors"):
                resp.failure(f"graph errors: {data['errors']}")
            elif not data.get("report"):
                resp.failure("empty report")
            else:
                resp.success()

    @task(1)
    def health(self):
        self.client.get("/health")
