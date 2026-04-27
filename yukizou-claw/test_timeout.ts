import { resolveAgentTimeoutMs } from "./src/agents/timeout.js";
import { loadConfig } from "./src/config/io.js";

async function test() {
  process.env.OPENCLAW_CONFIG_PATH = "/Users/kourins99/マイドライブ/tushareP/yukizou-claw/.config/openclaw.json";
  const cfg = await loadConfig();
  console.log("Config loaded:", JSON.stringify(cfg.agents.defaults, null, 2));

  const timeoutMs = resolveAgentTimeoutMs({
    cfg,
  });
  console.log("Resolved timeoutMs:", timeoutMs);
}

test();
