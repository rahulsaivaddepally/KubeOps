import React from "react";

const VARIANT_MAP = {
  healthy: "badge-green",
  running: "badge-green",
  resolved: "badge-green",
  approved: "badge-green",
  succeeded: "badge-green",
  allowed: "badge-green",
  success: "badge-green",
  actual: "badge-green",

  degraded: "badge-yellow",
  pending: "badge-yellow",
  awaiting_approval: "badge-yellow",
  estimate: "badge-yellow",
  warning: "badge-yellow",
  partially_resolved: "badge-yellow",

  critical: "badge-red",
  high: "badge-red",
  failed: "badge-red",
  rejected: "badge-red",
  denied: "badge-red",
  policy_blocked: "badge-red",
  oomkilled: "badge-red",
  crashloopbackoff: "badge-red",
  imagepullbackoff: "badge-red",

  medium: "badge-purple",
  open: "badge-blue",
  low: "badge-gray",
};

export default function StatusBadge({ value }) {
  const label = value ? String(value) : "unknown";
  const variant = VARIANT_MAP[label.toLowerCase()] || "badge-gray";
  return <span className={`badge ${variant}`}>{label.replace(/_/g, " ")}</span>;
}
