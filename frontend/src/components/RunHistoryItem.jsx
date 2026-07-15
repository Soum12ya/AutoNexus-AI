import "./RunHistoryItem.css";

const STATUS_META = {
  completed: { label: "OK", color: "var(--ok-green)" },
  pending_approval: { label: "HOLD", color: "var(--alert-red)" },
  error: { label: "ERR", color: "var(--alert-red)" },
};

export default function RunHistoryItem({ run, active, onClick }) {
  const meta = STATUS_META[run.status] || { label: run.status, color: "var(--paper-dim)" };
  return (
    <button className={`run-item ${active ? "run-item-active" : ""}`} onClick={onClick}>
      <span className="run-item-dot" style={{ background: meta.color }} />
      <span className="run-item-text">{run.request}</span>
      <span className="run-item-status mono" style={{ color: meta.color }}>{meta.label}</span>
    </button>
  );
}
