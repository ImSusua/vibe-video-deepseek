#!/usr/bin/env bash
# 让 Claude Code 走 DeepSeek Anthropic 兼容端点（官方接入方式，2026-12）。
# 用法：source assets/deepseek/claude-code-env.sh   然后正常启动 claude
# 需要先 export DEEPSEEK_API_KEY=sk-...

: "${DEEPSEEK_API_KEY:?请先设置 DEEPSEEK_API_KEY}"

export ANTHROPIC_BASE_URL="https://api.deepseek.com/anthropic"
export ANTHROPIC_AUTH_TOKEN="$DEEPSEEK_API_KEY"
export ANTHROPIC_MODEL="deepseek-flash[1m]"
export ANTHROPIC_DEFAULT_OPUS_MODEL="deepseek-flash[1m]"
export ANTHROPIC_DEFAULT_SONNET_MODEL="deepseek-flash[1m]"
export ANTHROPIC_DEFAULT_HAIKU_MODEL="deepseek-flash"
export CLAUDE_CODE_SUBAGENT_MODEL="deepseek-flash"
export CLAUDE_CODE_EFFORT_LEVEL="max"
export CLAUDE_CODE_AUTO_COMPACT_WINDOW="786432"

echo "[deepseek] ANTHROPIC_BASE_URL=$ANTHROPIC_BASE_URL"
echo "[deepseek] ANTHROPIC_MODEL=$ANTHROPIC_MODEL"
echo "[deepseek] 子代理模型=$CLAUDE_CODE_SUBAGENT_MODEL  effort=$CLAUDE_CODE_EFFORT_LEVEL"
echo "[提示] 大批量任务尽量排在空闲时段（非工作日 9-12 / 14-18 点）以省一半费用。"
