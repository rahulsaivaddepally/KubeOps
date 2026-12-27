import React from "react";
import { Loader2 } from "lucide-react";

export default function LoadingState({ message = "Loading live data from backend..." }) {
  return (
    <div className="state-box">
      <Loader2 size={24} className="spin" style={{ marginBottom: 8, color: "var(--accent)" }} />
      <p>{message}</p>
    </div>
  );
}
