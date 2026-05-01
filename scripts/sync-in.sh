#!/bin/bash
# sync-in.sh - 从 Gitee 拉取技能并同步到各 Agent 目录
set -e

AGENTS_DIR="$HOME/.agents"
REPO="$AGENTS_DIR/skills-center"
UNIFIED="$AGENTS_DIR/skills"

echo "=== 从 Gitee 拉取最新技能 ==="
cd "$REPO"
git pull --rebase

echo "=== 同步到统一目录 ==="
mkdir -p "$UNIFIED"
rsync -av --delete "$REPO/skills/" "$UNIFIED/"

echo "=== 同步到 Claude Code / Cowork ==="
mkdir -p "$HOME/.claude/skills"
rsync -av --delete "$UNIFIED/" "$HOME/.claude/skills/"

echo "✓ 技能已同步到所有 Agent 目录"
