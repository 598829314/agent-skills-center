#!/bin/bash
# install-links.sh - 为各 Agent 创建符号链接
set -e

AGENTS_DIR="$HOME/.agents"
SKILLS="$AGENTS_DIR/skills"

echo "=== 创建 Agent 符号链接 ==="

# Claude Code / Cowork
mkdir -p "$HOME/.claude/skills"
rsync -av --delete "$SKILLS/" "$HOME/.claude/skills/"
echo "✓ Claude Code / Cowork: ~/.claude/skills"

# Hermes (需要手动配置 config.yaml)
echo ""
echo "⚠ Hermes Agent 需要手动配置:"
echo "  在 ~/.hermes/config.yaml 中添加:"
echo "  skills:"
echo "    external_dirs:"
echo "      - $SKILLS"

echo ""
echo "✓ 符号链接创建完成"
