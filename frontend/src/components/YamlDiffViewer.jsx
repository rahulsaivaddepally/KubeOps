import React, { useMemo } from "react";

export default function YamlDiffViewer({ oldYaml = "", proposedYaml = "" }) {
  const { oldLines, newLines } = useMemo(() => {
    const a = oldYaml.split("\n");
    const b = proposedYaml.split("\n");
    const bSet = new Set(b);
    const aSet = new Set(a);

    return {
      oldLines: a.map((text, idx) => ({
        ln: idx + 1,
        text,
        changed: text.trim() !== "" && !bSet.has(text),
      })),
      newLines: b.map((text, idx) => ({
        ln: idx + 1,
        text,
        changed: text.trim() !== "" && !aSet.has(text),
      })),
    };
  }, [oldYaml, proposedYaml]);

  return (
    <div className="yaml-grid">
      <div className="yaml-pane">
        <div className="yaml-pane-header">Existing YAML (Current)</div>
        <div className="yaml-code">
          {oldLines.map((line) => (
            <div key={`old-${line.ln}`} className={`yaml-line ${line.changed ? "removed" : ""}`}>
              <span className="yaml-ln">{line.ln}</span>
              <span>{line.text || " "}</span>
            </div>
          ))}
        </div>
      </div>
      <div className="yaml-pane">
        <div className="yaml-pane-header">Proposed YAML (Recommended)</div>
        <div className="yaml-code">
          {newLines.map((line) => (
            <div key={`new-${line.ln}`} className={`yaml-line ${line.changed ? "added" : ""}`}>
              <span className="yaml-ln">{line.ln}</span>
              <span>{line.text || " "}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
