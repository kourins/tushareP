import { loadConfig } from "./src/config/config.js";

async function main() {
    const config = await loadConfig();
    console.log(JSON.stringify(config.agents?.defaults, null, 2));
}

main().catch(console.error);
