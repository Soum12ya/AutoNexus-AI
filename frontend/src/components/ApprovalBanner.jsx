import { useState } from "react";
import "./ApprovalBanner.css";

export default function ApprovalBanner({ payload, onDecide, deciding }) {
  const [approver, setApprover] = useState("");
  const [reason, setReason] = useState("");

  const canSubmit = approver.trim().length > 0 && !deciding;

  return (
    <div className="approval-banner">
      <div className="approval-banner-head">
        <span className="approval-flag">HOLD FOR REVIEW</span>
        <p>{payload.reason}</p>
      </div>

      {payload.critical_findings?.length > 0 && (
        <ul className="approval-flags-list">
          {payload.critical_findings.map((f, i) => (
            <li key={i} className="mono">{f}</li>
          ))}
        </ul>
      )}

      <div className="approval-form">
        <input
          className="approval-input"
          placeholder="your name / email"
          value={approver}
          onChange={(e) => setApprover(e.target.value)}
        />
        <input
          className="approval-input"
          placeholder="reason (optional, required on reject)"
          value={reason}
          onChange={(e) => setReason(e.target.value)}
        />
        <div className="approval-actions">
          <button
            className="btn btn-reject"
            disabled={!canSubmit || !reason.trim()}
            onClick={() => onDecide({ approved: false, approver, reason })}
          >
            Reject
          </button>
          <button
            className="btn btn-approve"
            disabled={!canSubmit}
            onClick={() => onDecide({ approved: true, approver, reason })}
          >
            {deciding ? "Submitting…" : "Approve & release"}
          </button>
        </div>
      </div>
    </div>
  );
}
