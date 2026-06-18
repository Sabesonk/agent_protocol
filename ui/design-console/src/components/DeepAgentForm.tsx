"use client";

import { useState } from "react";
import type {
  DeepAgentConfig,
  MCPServerConfig,
  SubagentConfig,
} from "../types/deep_agent";
import { DEFAULT_DEEP_AGENT_CONFIG, isConfigValid } from "../types/deep_agent";

interface DeepAgentFormProps {
  /** Called when the user clicks Save with a valid config. Returns the new assistantId. */
  onSave: (name: string, config: DeepAgentConfig) => Promise<string | null>;
  /** Called when the user clicks Run; receives the assistantId to open in agent-chat-ui. */
  onRun: (assistantId: string) => void;
  /** Externally controlled config (e.g. loaded from an existing assistant). */
  initialConfig?: Partial<DeepAgentConfig>;
  /** Externally controlled assistant name. */
  initialName?: string;
}

type MCPEntry = { key: string; transport: string; url: string };

function mcpEntriesToRecord(entries: MCPEntry[]): Record<string, MCPServerConfig> {
  const record: Record<string, MCPServerConfig> = {};
  for (const e of entries) {
    if (e.key.trim()) {
      record[e.key.trim()] = { transport: e.transport, url: e.url };
    }
  }
  return record;
}

/**
 * Deep Agent Design Console form (FR-10, FR-11, FR-12, Spec 3.5).
 *
 * Sections:
 *  Identity — assistant name
 *  Model — model string
 *  System prompt — multiline textarea
 *  MCP Servers — repeatable key/transport/url rows
 *  Subagents — repeatable cards: name, description, system_prompt, model, use_mcp_tools
 *
 * Save is disabled when model or system_prompt is empty (required fields).
 * Run opens agent-chat-ui with the saved assistantId.
 */
export function DeepAgentForm({
  onSave,
  onRun,
  initialConfig = DEFAULT_DEEP_AGENT_CONFIG,
  initialName = "",
}: DeepAgentFormProps) {
  const [name, setName] = useState(initialName);
  const [model, setModel] = useState(initialConfig.model ?? DEFAULT_DEEP_AGENT_CONFIG.model);
  const [systemPrompt, setSystemPrompt] = useState(initialConfig.system_prompt ?? "");
  const [mcpEntries, setMcpEntries] = useState<MCPEntry[]>(() => {
    const entries: MCPEntry[] = [];
    for (const [k, v] of Object.entries(initialConfig.mcp_servers ?? {})) {
      entries.push({ key: k, transport: v.transport, url: v.url });
    }
    return entries;
  });
  const [subagents, setSubagents] = useState<SubagentConfig[]>(
    initialConfig.subagents ?? []
  );

  const [savedAssistantId, setSavedAssistantId] = useState<string | null>(null);
  const [isSaving, setIsSaving] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);

  const config: DeepAgentConfig = {
    model,
    system_prompt: systemPrompt,
    mcp_servers: mcpEntriesToRecord(mcpEntries),
    subagents,
  };

  const canSave = isConfigValid(config);

  // ── MCP server handlers ────────────────────────────────────────────────

  function addMcpServer() {
    setMcpEntries((prev) => [
      ...prev,
      { key: "", transport: "http", url: "" },
    ]);
  }

  function updateMcpEntry(idx: number, field: keyof MCPEntry, value: string) {
    setMcpEntries((prev) =>
      prev.map((e, i) => (i === idx ? { ...e, [field]: value } : e))
    );
  }

  function removeMcpEntry(idx: number) {
    setMcpEntries((prev) => prev.filter((_, i) => i !== idx));
  }

  // ── Subagent handlers ──────────────────────────────────────────────────

  function addSubagent() {
    setSubagents((prev) => [
      ...prev,
      { name: "", description: "", system_prompt: "" },
    ]);
  }

  function updateSubagent(idx: number, field: keyof SubagentConfig, value: string | boolean) {
    setSubagents((prev) =>
      prev.map((s, i) => (i === idx ? { ...s, [field]: value } : s))
    );
  }

  function removeSubagent(idx: number) {
    setSubagents((prev) => prev.filter((_, i) => i !== idx));
  }

  // ── Save ───────────────────────────────────────────────────────────────

  async function handleSave() {
    if (!canSave) return;
    setIsSaving(true);
    setSaveError(null);
    try {
      const aid = await onSave(name, config);
      if (aid) {
        setSavedAssistantId(aid);
      }
    } catch (err: unknown) {
      setSaveError(err instanceof Error ? err.message : String(err));
    } finally {
      setIsSaving(false);
    }
  }

  // ── Run ────────────────────────────────────────────────────────────────

  function handleRun() {
    if (savedAssistantId) {
      onRun(savedAssistantId);
    }
  }

  // ── Render ─────────────────────────────────────────────────────────────

  return (
    <form aria-label="Deep Agent Design Console" onSubmit={(e) => e.preventDefault()}>

      {/* Identity */}
      <fieldset>
        <legend>Identity</legend>
        <label htmlFor="agent-name">Assistant name</label>
        <input
          id="agent-name"
          type="text"
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder="my-deep-agent"
          data-testid="input-name"
        />
      </fieldset>

      {/* Model */}
      <fieldset>
        <legend>Model</legend>
        <label htmlFor="agent-model">
          Model <span aria-label="required">*</span>
        </label>
        <input
          id="agent-model"
          type="text"
          value={model}
          onChange={(e) => setModel(e.target.value)}
          placeholder="anthropic:claude-sonnet-4-6"
          aria-required="true"
          aria-invalid={!model.trim()}
          data-testid="input-model"
        />
        {!model.trim() && (
          <span role="alert" data-testid="error-model">Model is required</span>
        )}
      </fieldset>

      {/* System Prompt */}
      <fieldset>
        <legend>System Prompt</legend>
        <label htmlFor="agent-system-prompt">
          System prompt <span aria-label="required">*</span>
        </label>
        <textarea
          id="agent-system-prompt"
          value={systemPrompt}
          onChange={(e) => setSystemPrompt(e.target.value)}
          placeholder="You are a helpful agent..."
          rows={6}
          aria-required="true"
          aria-invalid={!systemPrompt.trim()}
          data-testid="input-system-prompt"
        />
        {!systemPrompt.trim() && (
          <span role="alert" data-testid="error-system-prompt">System prompt is required</span>
        )}
      </fieldset>

      {/* MCP Servers */}
      <fieldset>
        <legend>MCP Servers</legend>
        {mcpEntries.map((entry, idx) => (
          <div key={idx} data-testid={`mcp-entry-${idx}`}>
            <label htmlFor={`mcp-key-${idx}`}>Server name</label>
            <input
              id={`mcp-key-${idx}`}
              type="text"
              value={entry.key}
              onChange={(e) => updateMcpEntry(idx, "key", e.target.value)}
              placeholder="math"
            />
            <label htmlFor={`mcp-transport-${idx}`}>Transport</label>
            <input
              id={`mcp-transport-${idx}`}
              type="text"
              value={entry.transport}
              onChange={(e) => updateMcpEntry(idx, "transport", e.target.value)}
              placeholder="http"
            />
            <label htmlFor={`mcp-url-${idx}`}>URL</label>
            <input
              id={`mcp-url-${idx}`}
              type="url"
              value={entry.url}
              onChange={(e) => updateMcpEntry(idx, "url", e.target.value)}
              placeholder="http://localhost:8000/mcp"
            />
            <button
              type="button"
              onClick={() => removeMcpEntry(idx)}
              aria-label={`Remove MCP server ${entry.key || idx}`}
            >
              Remove
            </button>
          </div>
        ))}
        <button type="button" onClick={addMcpServer} data-testid="add-mcp-server">
          + Add MCP Server
        </button>
      </fieldset>

      {/* Subagents */}
      <fieldset>
        <legend>Subagents</legend>
        {subagents.map((sub, idx) => (
          <div key={idx} data-testid={`subagent-card-${idx}`}>
            <label htmlFor={`sub-name-${idx}`}>Name *</label>
            <input
              id={`sub-name-${idx}`}
              type="text"
              value={sub.name}
              onChange={(e) => updateSubagent(idx, "name", e.target.value)}
              placeholder="math-subagent"
              aria-required="true"
            />
            <label htmlFor={`sub-desc-${idx}`}>Description *</label>
            <input
              id={`sub-desc-${idx}`}
              type="text"
              value={sub.description}
              onChange={(e) => updateSubagent(idx, "description", e.target.value)}
              placeholder="Handles math operations"
              aria-required="true"
            />
            <label htmlFor={`sub-prompt-${idx}`}>System prompt *</label>
            <textarea
              id={`sub-prompt-${idx}`}
              value={sub.system_prompt}
              onChange={(e) => updateSubagent(idx, "system_prompt", e.target.value)}
              rows={3}
              aria-required="true"
            />
            <label htmlFor={`sub-model-${idx}`}>Model (optional)</label>
            <input
              id={`sub-model-${idx}`}
              type="text"
              value={sub.model ?? ""}
              onChange={(e) => updateSubagent(idx, "model", e.target.value)}
              placeholder="anthropic:claude-haiku-4-5"
            />
            <label>
              <input
                type="checkbox"
                checked={sub.use_mcp_tools ?? false}
                onChange={(e) => updateSubagent(idx, "use_mcp_tools", e.target.checked)}
                data-testid={`sub-use-mcp-${idx}`}
              />
              Give MCP tools to this subagent
            </label>
            <button
              type="button"
              onClick={() => removeSubagent(idx)}
              aria-label={`Remove subagent ${sub.name || idx}`}
            >
              Remove subagent
            </button>
          </div>
        ))}
        <button type="button" onClick={addSubagent} data-testid="add-subagent">
          + Add Subagent
        </button>
      </fieldset>

      {/* Actions */}
      <div role="group" aria-label="Form actions">
        <button
          type="button"
          onClick={handleSave}
          disabled={!canSave || isSaving}
          aria-disabled={!canSave || isSaving}
          data-testid="btn-save"
        >
          {isSaving ? "Saving…" : "Save"}
        </button>
        <button
          type="button"
          onClick={handleRun}
          disabled={!savedAssistantId}
          aria-disabled={!savedAssistantId}
          data-testid="btn-run"
        >
          Run
        </button>
      </div>

      {saveError && (
        <div role="alert" data-testid="save-error">
          Save failed: {saveError}
        </div>
      )}
      {savedAssistantId && (
        <div data-testid="saved-assistant-id">
          Saved: <code>{savedAssistantId}</code>
        </div>
      )}
    </form>
  );
}
