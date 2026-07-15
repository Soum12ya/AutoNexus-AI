const API_BASE = import.meta.env.VITE_API_URL || "http://localhost:8000";

async function request(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = await res.json();
      detail = body.detail || JSON.stringify(body);
    } catch {
      /* non-JSON error body, keep statusText */
    }
    throw new Error(detail);
  }
  return res.json();
}

export const api = {
  health: () => request("/health"),
  analyze: (userRequest) =>
    request("/analyze", { method: "POST", body: JSON.stringify({ request: userRequest }) }),
  approve: (runId, decision) =>
    request(`/runs/${runId}/approve`, { method: "POST", body: JSON.stringify(decision) }),
  getRun: (runId) => request(`/runs/${runId}`),
  listRuns: () => request("/runs"),
};

export { API_BASE };
