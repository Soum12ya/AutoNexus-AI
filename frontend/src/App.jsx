import { useEffect, useState, useCallback } from "react";
import { api, API_BASE } from "./api";
import AgentPanel from "./components/AgentPanel";
import ApprovalBanner from "./components/ApprovalBanner";
import RunHistoryItem from "./components/RunHistoryItem";
import "./App.css";

const SAMPLE_REQUESTS = [
  "risk report on brake pads",
  "cost analysis for battery module suppliers",
  "performance and OEE update for all plants",
  "full quarterly analytics update",
];

export default function App() {
  const [requestText, setRequestText] = useState("");
  const [runs, setRuns] = useState([]);
  const [activeRun, setActiveRun] = useState(null);
  const [loading, setLoading] = useState(false);
  const [deciding, setDeciding] = useState(false);
  const [error, setError] = useState(null);
  const [backendUp, setBackendUp] = useState(null);

  useEffect(() => {
    api.health().then(() => setBackendUp(true)).catch(() => setBackendUp(false));
    api.listRuns().then(setRuns).catch(() => {});
  }, []);

  const refreshRuns = useCallback(() => {
    api.listRuns().then(setRuns).catch(() => {});
  }, []);

  async function runAnalysis(text) {
    if (!text.trim() || loading) return;
    setLoading(true);
    setError(null);
    try {
      const result = await api.analyze(text.trim());
      setActiveRun(result);
      setRequestText("");
      refreshRuns();
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }

  async function openRun(runId) {
    setError(null);
    try {
      const result = await api.getRun(runId);
      setActiveRun(result);
    } catch (e) {
      setError(e.message);
    }
  }

  async function handleDecision(decision) {
    if (!activeRun) return;
    setDeciding(true);
    setError(null);
    try {
      const result = await api.approve(activeRun.run_id, decision);
      setActiveRun(result);
      refreshRuns();
    } catch (e) {
      setError(e.message);
    } finally {
      setDeciding(false);
    }
  }

  const hasFindings =
    activeRun && (activeRun.risk_findings || activeRun.performance_findings || activeRun.cost_findings);

  return (
    <div className="shell">
      <aside className="console">
        <div className="console-brand">
          <span className="console-brand-mark mono">▲</span>
          <div>
            <div className="console-brand-title">Fleet Analytics Console</div>
            <div className="eyebrow console-brand-sub">
              backend {backendUp === null ? "checking…" : backendUp ? "online" : "offline"}
            </div>
          </div>
        </div>

        <div className="console-form">
          <span className="eyebrow">New analysis request</span>
          <textarea
            className="console-textarea"
            placeholder="e.g. risk report on brake pads"
            value={requestText}
            onChange={(e) => setRequestText(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) runAnalysis(requestText);
            }}
            rows={3}
          />
          <button
            className="btn btn-run"
            disabled={loading || !requestText.trim()}
            onClick={() => runAnalysis(requestText)}
          >
            {loading ? "Running agents…" : "Run analysis"}
          </button>
          <div className="console-samples">
            {SAMPLE_REQUESTS.map((s) => (
              <button key={s} className="sample-chip" onClick={() => runAnalysis(s)} disabled={loading}>
                {s}
              </button>
            ))}
          </div>
        </div>

        <div className="console-history">
          <span className="eyebrow">Run history</span>
          <div className="console-history-list">
            {runs.length === 0 && <p className="console-empty">No runs yet.</p>}
            {runs.map((r) => (
              <RunHistoryItem
                key={r.run_id}
                run={r}
                active={activeRun?.run_id === r.run_id}
                onClick={() => openRun(r.run_id)}
              />
            ))}
          </div>
        </div>

        <div className="console-footer eyebrow">{API_BASE}</div>
      </aside>

      <main className="main-panel">
        {error && <div className="error-strip">{error}</div>}

        {!activeRun && !loading && (
          <div className="empty-state">
            <span className="empty-state-mark mono">◈</span>
            <h2>No run selected</h2>
            <p>
              Submit a request in the console, or pick a sample query, to route it through the
              Risk, Performance, and Cost specialist agents.
            </p>
          </div>
        )}

        {loading && (
          <div className="empty-state">
            <span className="empty-state-mark mono pulse">◈</span>
            <h2>Agents running…</h2>
            <p>Routing request, querying the warehouse, validating findings.</p>
          </div>
        )}

        {activeRun && !loading && (
          <div className="report">
            <header className="report-head">
              <span className="eyebrow">run · {activeRun.run_id.slice(0, 8)}</span>
              <h1>{activeRun.request}</h1>
            </header>

            {activeRun.approval_required && (
              <ApprovalBanner
                payload={activeRun.approval_payload}
                onDecide={handleDecision}
                deciding={deciding}
              />
            )}

            {activeRun.approval_status && (
              <div className={`approval-resolved ${activeRun.approval_status.approved ? "resolved-ok" : "resolved-rejected"}`}>
                <span className="mono">
                  {activeRun.approval_status.approved ? "APPROVED" : "REJECTED"}
                </span>
                <span>
                  by {activeRun.approval_status.approver}
                  {activeRun.approval_status.reason && ` — ${activeRun.approval_status.reason}`}
                </span>
              </div>
            )}

            {!hasFindings && !activeRun.approval_required && (
              <p className="console-empty">No findings returned for this request.</p>
            )}

            <div className="agent-grid">
              <AgentPanel agentKey="risk" data={activeRun.risk_findings} confidenceScore={activeRun.confidence_scores?.risk} />
              <AgentPanel agentKey="performance" data={activeRun.performance_findings} confidenceScore={activeRun.confidence_scores?.performance} />
              <AgentPanel agentKey="cost" data={activeRun.cost_findings} confidenceScore={activeRun.confidence_scores?.cost} />
            </div>

            {activeRun.validation_notes?.length > 0 && (
              <details className="validation-trail">
                <summary className="eyebrow">Validation trail ({activeRun.validation_notes.length} checks)</summary>
                <div className="validation-list">
                  {activeRun.validation_notes.map((n, i) => (
                    <div key={i} className={`validation-row ${n.passed ? "v-pass" : "v-fail"}`}>
                      <span className="mono">{n.passed ? "✓" : "✕"}</span>
                      <span className="mono">{n.agent}.{n.check}</span>
                      <span className="validation-detail">{n.detail}</span>
                    </div>
                  ))}
                </div>
              </details>
            )}
          </div>
        )}
      </main>
    </div>
  );
}
