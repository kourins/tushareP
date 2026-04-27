// Narrow plugin-sdk surface for the bundled copilot-proxy plugin.

export { definePluginEntry } from "./core.js";
export type {
  OpenClawPluginApi,
  ProviderAuthContext,
  ProviderAuthResult,
} from "../plugins/types.js";
