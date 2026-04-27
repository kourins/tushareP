// Narrow plugin-sdk surface for the bundled phone-control plugin.

export { definePluginEntry } from "./core.js";
export type {
  OpenClawPluginApi,
  OpenClawPluginCommandDefinition,
  OpenClawPluginService,
  PluginCommandContext,
} from "../plugins/types.js";
