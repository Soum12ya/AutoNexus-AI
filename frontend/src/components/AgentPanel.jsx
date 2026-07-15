import FindingCard from "./FindingCard";
import Gauge from "./Gauge";
import "./AgentPanel.css";

const AGENT_META = {
  risk: { label: "Risk Analysis", icon: "⚠" },
  performance: { label: "Performance", icon: "◎" },
  cost: { label: "Cost Analysis", icon: "$" },
};

export default function AgentPanel({ agentKey, data, confidenceScore }) {
  if (!data) return null;
  const meta = AGENT_META[agentKey] || { label: agentKey, icon: "•" };
  const worstSeverity = data.findings.reduce((worst, f) => {
    const order = { low: 0, medium: 1, high: 2, critical: 3 };
    return order[f.severity] > order[worst] ? f.severity : worst;
  }, "low");

  return (
    <section className="agent-panel">
      <header className="agent-panel-head">
        <span className="agent-icon mono">{meta.icon}</span>
        <h3>{meta.label}</h3>
        <div className="agent-panel-dial">
          <Gauge value={confidenceScore} severity={worstSeverity} />
        </div>
      </header>
      <div className="agent-panel-body">
        {data.findings.map((f, i) => (
          <FindingCard key={i} finding={f} />
        ))}
      </div>
    </section>
  );
}
