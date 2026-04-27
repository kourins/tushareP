#!/bin/bash
# ============================================================
# openclaw-start.sh
# ローカル開発用 OpenClaw Gateway 起動スクリプト
#
# shared_config/key/ 配下のキーファイルから環境変数を設定し、
# OpenClaw Gateway を起動します。
# ============================================================

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SHARED_KEY_DIR="$SCRIPT_DIR/shared_config/key"

# --- キーファイルから環境変数を読み込む ---
load_json_key() {
  local file="$1"
  python3 -c "import json; print(json.load(open('$file'))['api_key'])" 2>/dev/null
}

echo "🔑 Loading API keys from: $SHARED_KEY_DIR"

# --- 既存のGatewayを停止 ---
echo "🛑 Stopping any existing gateway..."
pkill -f "src/entry.ts gateway" 2>/dev/null || true
pkill -f "openclaw-gateway" 2>/dev/null || true
# ポート 18789 を使用しているプロセスも確実に停止
lsof -ti :18789 | xargs kill 2>/dev/null || true
sleep 2
echo "✅ Existing gateway stopped"

export TUSHARE_TOKEN=$(load_json_key "$SHARED_KEY_DIR/tushare_api_key.json")
export DEEPSEEK_API_KEY=$(load_json_key "$SHARED_KEY_DIR/deepseek_api_key.json")
export GEMINI_API_KEY=$(load_json_key "$SHARED_KEY_DIR/gemini_api_key.json")

if [ -z "$TUSHARE_TOKEN" ]; then
  echo "⚠️  Warning: TUSHARE_TOKEN could not be loaded"
fi

if [ -z "$DEEPSEEK_API_KEY" ]; then
  echo "❌ Error: DEEPSEEK_API_KEY could not be loaded"
  exit 1
fi

echo "✅ Keys loaded successfully"

# --- OpenClaw Gateway 起動 ---
OPENCLAW_CONFIG_PATH="$SCRIPT_DIR/yukizou-claw/.config/openclaw.json" \
OPENCLAW_LOG_LEVEL="${OPENCLAW_LOG_LEVEL:-info}" \
npx tsx "$SCRIPT_DIR/yukizou-claw/src/entry.ts" gateway
