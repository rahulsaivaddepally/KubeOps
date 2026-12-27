import React from "react";
import { Inbox } from "lucide-react";

export default function EmptyState({ title = "No records yet", description = "", action = null }) {
  return (
    <div className="state-box">
      <Inbox size={26} style={{ marginBottom: 8, color: "var(--text-muted)" }} />
      <h3 style={{ fontSize: 15, color: "var(--text-primary)", marginBottom: 4 }}>{title}</h3>
      {description && <p style={{ fontSize: 13, marginBottom: action ? 14 : 0 }}>{description}</p>}
      {action}
    </div>
  );
}
