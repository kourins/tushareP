import { type ModelCatalogEntry } from "../agents/model-catalog.js";

export type GatewayModelChoice = ModelCatalogEntry;

export function __resetModelCatalogCacheForTest() {}

export async function loadGatewayModelCatalog(): Promise<GatewayModelChoice[]> {
  return [
    {
      id: "local-llm",
      name: "Local LLM",
      provider: "ollama",
      input: ["text", "image"],
    },
    {
      id: "deepseek-chat",
      name: "Deepseek API",
      provider: "openai",
      input: ["text"],
    },
    {
      id: "tushare-model",
      name: "TUSHARE API",
      provider: "tushare",
      input: ["text"],
    },
  ];
}
