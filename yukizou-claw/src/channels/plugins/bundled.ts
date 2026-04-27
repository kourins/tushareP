


























import type { ChannelId, ChannelPlugin } from "./types.js";

export const bundledChannelPlugins = [] as ChannelPlugin[];

export const bundledChannelSetupPlugins = [] as ChannelPlugin[];

const bundledChannelPluginsById = new Map<string, ChannelPlugin>();

export function getBundledChannelPlugin(id: ChannelId): ChannelPlugin | undefined {
  return bundledChannelPluginsById.get(id);
}

export function requireBundledChannelPlugin(id: ChannelId): ChannelPlugin {
  const plugin = getBundledChannelPlugin(id);
  if (!plugin) {
    throw new Error(`missing bundled channel plugin: ${id}`);
  }
  return plugin;
}

export const bundledChannelRuntimeSetters = {
  setDiscordRuntime: () => {},
  setLineRuntime: () => {},
  setTelegramRuntime: () => {},
};

