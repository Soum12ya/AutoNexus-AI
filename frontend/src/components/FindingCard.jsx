import Gauge from "./Gauge";
import "./FindingCard.css";

export default function FindingCard({ finding }) {
  return (
    <div className={`finding-card severity-${finding.severity}`}>
      <div className="finding-card-head">
        <span className={`severity-chip severity-${finding.severity}`}>
          {finding.severity}
        </span>
        <h4>{finding.headline}</h4>
      </div>

      <p className="finding-narrative">{finding.narrative}</p>

      {finding.metrics?.length > 0 && (
        <div className="finding-metrics">
          {finding.metrics.map((m) => (
            <div key={m.name} className="metric-row">
              <span className="metric-name mono">{m.name}</span>
              <span className="metric-value mono">
                {m.value}
                <span className="metric-unit">{m.unit}</span>
                {m.trend && <span className={`metric-trend trend-${m.trend}`}>
                  {m.trend === "up" ? "▲" : m.trend === "down" ? "▼" : "—"}
                </span>}
              </span>
              {m.citation && (
                <span className="metric-citation mono" title={m.citation.query}>
                  {m.citation.source}
                </span>
              )}
            </div>
          ))}
        </div>
      )}

      <Gauge value={finding.confidence} severity={finding.severity} label="confidence" />
    </div>
  );
}
