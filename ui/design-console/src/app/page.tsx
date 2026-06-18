"use client";

/**
 * Deep Agent Design Console — main page (U013, FR-10, FR-11, FR-12, Spec 3.5).
 *
 * Authors a DeepAgentConfig via the form, previews JSON in real time,
 * saves it as an Aegra assistant, and opens agent-chat-ui to run it.
 */

import { useState } from "react";
import { DeepAgentForm } from "../components/DeepAgentForm";
import { JsonPreview } from "../components/JsonPreview";
import type { DeepAgentConfig } from "../types/deep_agent";
import { DEFAULT_DEEP_AGENT_CONFIG } from "../types/deep_agent";

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:2026";
const AGENT_CHAT_UI_URL = process.env.NEXT_PUBLIC_AGENT_CHAT_UI_URL ?? "http://localhost:3000";

async function saveAssistant(name: string, config: DeepAgentConfig): Promise<string | null> {
  // Use @langchain/langgraph-sdk (FR-11)
  const { Client } = await import("@langchain/langgraph-sdk");
  const client = new Client({ apiUrl: API_URL });
  const assistant = await client.assistants.create({
    graphId: "deep",
    config: { configurable: config },
    name: name || "design-console-agent",
    metadata: { source: "design-console" },
  });
  return (assistant as Record<string, string>)["assistant_id"] ?? null;
}

function openAgentChatUI(assistantId: string) {
  window.open(`${AGENT_CHAT_UI_URL}/?assistantId=${encodeURIComponent(assistantId)}`, "_blank");
}

export default function DesignConsolePage() {
  const [liveConfig, setLiveConfig] = useState<Partial<DeepAgentConfig>>(
    DEFAULT_DEEP_AGENT_CONFIG
  );

  return (
    <main>
      <h1>Deep Agent Design Console</h1>
      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "2rem" }}>
        <DeepAgentForm
          onSave={saveAssistant}
          onRun={openAgentChatUI}
          initialConfig={DEFAULT_DEEP_AGENT_CONFIG}
        />
        <JsonPreview config={liveConfig} />
      </div>
    </main>
  );
}
