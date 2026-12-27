import React from "react";

const STEPS = [
  { key: "discovery", label: "1. Discovery" },
  { key: "diagnostics", label: "2. Diagnostics" },
  { key: "capacity", label: "3. Capacity" },
  { key: "manifest", label: "4. Manifest" },
  { key: "policy", label: "5. Policy" },
  { key: "approval", label: "6. Human Approval" },
  { key: "remediation", label: "7. Remediation" },
  { key: "verification", label: "8. Verification" },
  { key: "report", label: "9. Final Report" },
];

export default function WorkflowStepper({ status = "awaiting_approval" }) {
  let completedUpTo = 4;
  let activeIdx = 5;

  if (status === "healthy" || status === "policy_blocked") {
    completedUpTo = 4;
    activeIdx = 8;
  } else if (status === "awaiting_approval") {
    completedUpTo = 4;
    activeIdx = 5;
  } else if (status === "rejected") {
    completedUpTo = 5;
    activeIdx = 8;
  } else if (status === "resolved" || status === "partially_resolved" || status === "verified") {
    completedUpTo = 8;
    activeIdx = -1;
  }

  return (
    <div className="stepper">
      {STEPS.map((step, idx) => {
        const cls = idx <= completedUpTo ? "done" : idx === activeIdx ? "active" : "";
        return (
          <span key={step.key} className={`step-item ${cls}`}>
            {step.label}
          </span>
        );
      })}
    </div>
  );
}
