/**
 * DeepAgentConfig TypeScript contract (U013, FR-12).
 *
 * These types are the single source of truth shared between the Design Console UI
 * and the Python factory (graphs/schemas.py). Field names and optionality must stay
 * in sync — any divergence breaks the factory's config.configurable parsing.
 *
 * Python equivalent: graphs/schemas.py SubagentConfig / MCPServerConfig / DeepAgentConfig
 */

export interface SubagentConfig {
  name: string;
  description: string;
  system_prompt: string;
  model?: string;
  use_mcp_tools?: boolean;
}

export interface MCPServerConfig {
  transport: string;
  url: string;
}

export interface DeepAgentConfig {
  model: string;
  system_prompt: string;
  mcp_servers?: Record<string, MCPServerConfig>;
  subagents?: SubagentConfig[];
}

/** Default values used when no config is loaded. */
export const DEFAULT_DEEP_AGENT_CONFIG: DeepAgentConfig = {
  model: "anthropic:claude-sonnet-4-6",
  system_prompt: "",
  mcp_servers: {},
  subagents: [],
};

/** Required fields that must be non-empty before Save is enabled (FR-10). */
export const REQUIRED_FIELDS: (keyof DeepAgentConfig)[] = ["model", "system_prompt"];

/** Validate a DeepAgentConfig has the required fields populated. */
export function isConfigValid(cfg: Partial<DeepAgentConfig>): cfg is DeepAgentConfig {
  return Boolean(cfg.model?.trim()) && Boolean(cfg.system_prompt?.trim());
}
