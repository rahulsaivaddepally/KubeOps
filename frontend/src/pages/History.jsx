import React, { useEffect, useState } from "react";
import { api } from "../services/api";
import StatusBadge from "../components/StatusBadge";
import LoadingState from "../components/LoadingState";
import ErrorState from "../components/ErrorState";
import EmptyState from "../components/EmptyState";

export default function History() {
  const [tab, setTab] = useState("reports");
  const [reports, setReports] = useState([]);
  const [remediations, setRemediations] = useState([]);
  const [auditLogs, setAuditLogs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const load = async () => {
    setLoading(true);
    setError("");
    try {
      const [rep, rem, aud] = await Promise.all([
        api.getHistoryReports(),
        api.getHistoryRemediations(),
        api.getAuditLogs(),
      ]);
      setReports(rep);
      setRemediations(rem);
      setAuditLogs(aud);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  if (loading) return <LoadingState />;
  if (error) return <ErrorState message={error} onRetry={load} />;

  return (
    <div>
      <div className="page-header">
        <div>
          <h2>History &amp; Audit Logs</h2>
          <p>Sanitized diagnostic history, remediation records, and security audit trail (secrets never stored).</p>
        </div>
      </div>

      <div className="tabs">
        <button className={`tab-btn ${tab === "reports" ? "active" : ""}`} onClick={() => setTab("reports")}>
          Diagnostic Reports ({reports.length})
        </button>
        <button className={`tab-btn ${tab === "remediations" ? "active" : ""}`} onClick={() => setTab("remediations")}>
          Remediation History ({remediations.length})
        </button>
        <button className={`tab-btn ${tab === "audit" ? "active" : ""}`} onClick={() => setTab("audit")}>
          Audit Logs ({auditLogs.length})
        </button>
      </div>

      {tab === "reports" && (
        <div className="card">
          {reports.length === 0 ? (
            <EmptyState title="No diagnostic reports yet" />
          ) : (
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>ID</th>
                    <th>Time</th>
                    <th>Namespace</th>
                    <th>Source</th>
                    <th>Status</th>
                    <th>Summary</th>
                  </tr>
                </thead>
                <tbody>
                  {reports.map((r) => (
                    <tr key={r.id}>
                      <td>#{r.id}</td>
                      <td style={{ fontSize: 12 }}>{new Date(r.created_at).toLocaleString()}</td>
                      <td><code>{r.namespace}</code></td>
                      <td>{r.data_source}</td>
                      <td><StatusBadge value={r.status} /></td>
                      <td style={{ fontSize: 12.5 }}>{r.summary}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {tab === "remediations" && (
        <div className="card">
          {remediations.length === 0 ? (
            <EmptyState title="No remediation actions executed yet" />
          ) : (
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Time</th>
                    <th>Target</th>
                    <th>Action</th>
                    <th>Status</th>
                    <th>Executed By</th>
                    <th>Details</th>
                  </tr>
                </thead>
                <tbody>
                  {remediations.map((r) => (
                    <tr key={r.id}>
                      <td style={{ fontSize: 12 }}>{new Date(r.executed_at).toLocaleString()}</td>
                      <td><code>{r.target_namespace}/{r.target_name}</code></td>
                      <td>{r.action}</td>
                      <td><StatusBadge value={r.status} /></td>
                      <td>{r.executed_by}</td>
                      <td style={{ fontSize: 12.5 }}>{r.response_summary || r.error_message || "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {tab === "audit" && (
        <div className="card">
          {auditLogs.length === 0 ? (
            <EmptyState title="No audit logs yet" />
          ) : (
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Time</th>
                    <th>Actor</th>
                    <th>Action</th>
                    <th>Resource</th>
                    <th>Namespace</th>
                    <th>Outcome</th>
                  </tr>
                </thead>
                <tbody>
                  {auditLogs.map((a) => (
                    <tr key={a.id}>
                      <td style={{ fontSize: 12 }}>{new Date(a.created_at).toLocaleString()}</td>
                      <td>{a.actor}</td>
                      <td><code>{a.action}</code></td>
                      <td>{a.resource_type}/{a.resource_name}</td>
                      <td><code>{a.namespace || "—"}</code></td>
                      <td><StatusBadge value={a.outcome} /></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
