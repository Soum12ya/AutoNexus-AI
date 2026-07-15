import "./Gauge.css";

const SEVERITY_COLOR = {
  critical: "var(--alert-red)",
  high: "var(--caution-amber)",
  medium: "var(--caution-amber)",
  low: "var(--ok-green)",
};

/**
 * A horizontal instrument-strip meter, echoing the tick marks on a
 * vehicle gauge cluster. Used for per-finding and per-agent confidence
 * readouts -- deliberately the one recurring motif across the UI rather
 * than a generic donut chart or progress bar.
 */
export default function Gauge({ value, severity = "medium", label }) {
  const pct = Math.max(0, Math.min(1, value ?? 0));
  const color = SEVERITY_COLOR[severity] || "var(--signal-teal)";
  const ticks = Array.from({ length: 11 }, (_, i) => i / 10);

  return (
    <div className="gauge">
      {label && <span className="gauge-label eyebrow">{label}</span>}
      <div className="gauge-track">
        <div className="gauge-ticks">
          {ticks.map((t) => (
            <span key={t} className="gauge-tick" style={{ left: `${t * 100}%` }} />
          ))}
        </div>
        <div
          className="gauge-fill"
          style={{ width: `${pct * 100}%`, background: color }}
        />
        <div className="gauge-needle" style={{ left: `${pct * 100}%`, borderColor: color }} />
      </div>
      <span className="gauge-value mono">{(pct * 100).toFixed(0)}%</span>
    </div>
  );
}
