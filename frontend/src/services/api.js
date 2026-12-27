/**
 * Centralized REST API client for communicating with the FastAPI backend.
 * No Kubernetes credentials or secrets are ever stored in the browser.
 */

const BASE_URL = (import.meta.env.VITE_API_BASE_URL ?? "").replace(/\/$/, "");

async function request(path, options = {}) {
  const url = `${BASE_URL}${path}`;
  const response = await fetch(url, {
    headers: {
      "Content-Type": "application/json",
      ...(options.headers || {}),
    },
    ...options,
  });

  if (!response.ok) {
    let message = `Request failed (${response.status})`;
    try {
      const errBody = await response.json();
      if (errBody?.detail) {
        message = typeof errBody.detail === "string" ? errBody.detail : JSON.stringify(errBody.detail);
      }
    } catch {
      // Keep default status message
    }
    throw new Error(message);
  }
  return response.json();
}

export const api = {
  getSystemInfo: () => request("/api/system/info"),
  getClusterOverview: () => request("/api/cluster/overview"),
  getNamespaces: () => request("/api/cluster/namespaces"),
  getDeployments: (namespace) => request(`/api/cluster/deployments?namespace=${encodeURIComponent(namespace)}`),
  getPods: (namespace) => request(`/api/cluster/pods?namespace=${encodeURIComponent(namespace)}`),
  getEvents: (namespace) => request(`/api/cluster/events?namespace=${encodeURIComponent(namespace)}`),
  getPodLogs: (namespace, podName) =>
    request(`/api/cluster/pods/${encodeURIComponent(namespace)}/${encodeURIComponent(podName)}/logs`),
  runRbacCheck: (payload) =>
    request("/api/cluster/rbac-check", { method: "POST", body: JSON.stringify(payload) }),
  resetMockCluster: () => request("/api/cluster/mock/reset", { method: "POST" }),

  runDiagnosis: (namespace, targetDeployment = null, requestedBy = "platform-operator") =>
    request("/api/workflows/diagnose", {
      method: "POST",
      body: JSON.stringify({
        namespace,
        target_deployment: targetDeployment || null,
        requested_by: requestedBy,
      }),
    }),
  listWorkflows: () => request("/api/workflows"),
  getWorkflowDetail: (reportId) => request(`/api/workflows/${reportId}`),
  getWorkflowYaml: (reportId) => request(`/api/workflows/${reportId}/yaml`),

  getApprovals: () => request("/api/approvals"),
  approveRecommendation: (id, operatorName, comment = "") =>
    request(`/api/approvals/${id}/approve`, {
      method: "POST",
      body: JSON.stringify({ operator_name: operatorName, comment }),
    }),
  rejectRecommendation: (id, operatorName, comment = "") =>
    request(`/api/approvals/${id}/reject`, {
      method: "POST",
      body: JSON.stringify({ operator_name: operatorName, comment }),
    }),

  getHistoryReports: () => request("/api/history/reports"),
  getHistoryIncidents: (severity = "") =>
    request(`/api/history/incidents${severity ? `?severity=${encodeURIComponent(severity)}` : ""}`),
  getHistoryRemediations: () => request("/api/history/remediations"),
  getHistoryVerifications: () => request("/api/history/verifications"),
  getAuditLogs: () => request("/api/history/audit-logs"),
};
