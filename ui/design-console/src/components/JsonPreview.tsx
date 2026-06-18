"use client";

import type { DeepAgentConfig } from "../types/deep_agent";

interface JsonPreviewProps {
  config: Partial<DeepAgentConfig>;
}

/**
 * Live JSON preview of the assembled DeepAgentConfig (FR-10, FR-12).
 *
 * Updates within one render cycle whenever the parent form state changes.
 * The JSON shown is exactly what will be sent as config.configurable on Save.
 */
export function JsonPreview({ config }: JsonPreviewProps) {
  const json = JSON.stringify(config, null, 2);
  return (
    <section aria-label="DeepAgentConfig JSON preview">
      <h2>JSON Preview</h2>
      <pre
        aria-live="polite"
        aria-atomic="true"
        data-testid="json-preview"
        style={{
          background: "#1e1e1e",
          color: "#d4d4d4",
          padding: "1rem",
          borderRadius: "4px",
          overflow: "auto",
          maxHeight: "480px",
          fontFamily: "monospace",
          fontSize: "0.85rem",
          whiteSpace: "pre",
        }}
      >
        {json}
      </pre>
    </section>
  );
}
