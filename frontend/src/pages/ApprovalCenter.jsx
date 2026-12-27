import React, { useEffect, useState } from "react";
import { Check, ShieldAlert, X } from "lucide-react";
import { api } from "../services/api";
import StatusBadge from "../components/StatusBadge";
import LoadingState from "../components/LoadingState";
import ErrorState from "../components/ErrorState";
import EmptyState from "../components/EmptyState";

export default function ApprovalCenter() {
  const [data, setData] = useState({ pending: [], history: [] });
  const [operatorName, setOperatorName] = useState("platform-operator");
  const [comment, setComment] = useState("");
  const [busyId, setBusyId] = useState(null);
  const [feedback, setFeedback] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const load = async () => {
    setLoading(true);
    setError("");
    try {
      const res = await api.getApprovals();
      setData(res);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const handleDecision = async (recId, decision) => {
    setBusyId(recId);
    setFeedback(null);
    setError("");
    try {
      if (decision === "approve") {
        const res = await api.approveRecommendation(recId, operatorName, comment);
        setFeedback({
          type: "success",
          text: `Approved recommendation #${recId}. Remediation status: ${res.remediation?.status}. ${res.final_report}`,
        });
      } else {
        await api.rejectRecommendation(recId, operatorName, comment);
        setFeedback({
          type: "info",
          text: `Rejected recommendation #${recId}. No Kubernetes changes were applied.`,
        });
      }
      setComment("");
      await load();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusyId(null);
    }
  };

  if (loading) return <LoadingState />;

  return (
    <div>
      <div className="page-header">
        <div>
          <h2>Approval Center</h2>
          <p>Human-in-the-loop gate: NO cluster change is executed until a human explicitly approves it.</p>
        </div>
      </div>

      <div className="banner banner-info">
        <ShieldAlert size={18} style={{ flexShrink: 0, marginTop: 2 }} />
        <span>
          Every approval triggers server-side RBAC re-verification, Policy Engine re-validation, controlled Deployment
          patching, and automatic Verification Agent checks.
        </span>
      </div>

      {error && <ErrorState message={error} onRetry={load} />}
      {feedback && (
        <div className={`banner ${feedback.type === "success" ? "banner-success" : "banner-info"}`}>
          {feedback.text}
        </div>
      )}

      <div className="card">
        <div className="card-title">Operator Review Details</div>
        <div className="row-actions">
          <input
            value={operatorName}
            onChange={(e) => setOperatorName(e.target.value)}
            placeholder="Operator name"
            style={{ width: 220 }}
          />
          <input
            value={comment}
            onChange={(e) => setComment(e.target.value)}
            placeholder="Optional approval/rejection note"
            style={{ flex: 1, minWidth: 260 }}
          />
        </div>
      </div>

      <div className="card">
        <div className="card-title">Pending Approvals ({data.pending.length})</div>
        {data.pending.length === 0 ? (
          <EmptyState
            title="No pending approvals"
            description="When a diagnostic run produces a policy-compliant recommendation, it will pause here for review."
          />
        ) : (
          data.pending.map((item) => (
            <div
              key={item.id}
              style={{
                border: "1px solid var(--border)",
                borderRadius: 10,
                padding: 16,
                marginBottom: 12,
              }}
            >
              <div className="row-actions" style={{ justifyContent: "space-between", marginBottom: 8 }}>
                <div className="row-actions">
                  <strong>{item.resource_kind}/{item.resource_name}</strong>
                  <code>{item.namespace}</code>
                  <StatusBadge value={item.policy_passed ? "allowed" : "denied"} />
                </div>
                <div className="row-actions">
                  <button
                    className="btn btn-success"
                    disabled={busyId === item.id || !item.policy_passed}
                    onClick={() => handleDecision(item.id, "approve")}
                  >
                    <Check size={14} /> Approve &amp; Remediate
                  </button>
                  <button
                    className="btn btn-danger"
                    disabled={busyId === item.id}
                    onClick={() => handleDecision(item.id, "reject")}
                  >
                    <X size={14} /> Reject
                  </button>
                </div>
              </div>
              <p style={{ fontSize: 13.5, marginBottom: 8 }}>{item.summary}</p>
              {item.diff_text && <pre className="log-box">{item.diff_text}</pre>}
            </div>
          ))
        )}
      </div>

      <div className="card">
        <div className="card-title">Approval History ({data.history.length})</div>
        {data.history.length === 0 ? (
          <EmptyState title="No approval decisions recorded yet" />
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Time</th>
                  <th>Resource</th>
                  <th>Namespace</th>
                  <th>Operator</th>
                  <th>Decision</th>
                  <th>Comment</th>
                </tr>
              </thead>
              <tbody>
                {data.history.map((h) => (
                  <tr key={h.id}>
                    <td style={{ fontSize: 12 }}>{new Date(h.decided_at).toLocaleString()}</td>
                    <td>{h.resource_name}</td>
                    <td><code>{h.namespace}</code></td>
                    <td>{h.operator_name}</td>
                    <td><StatusBadge value={h.decision} /></td>
                    <td style={{ fontSize: 12.5 }}>{h.comment || "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
