#!/bin/bash
# push-out.sh - 推送技能更新到 Gitee
set -e

REPO="$HOME/.agents/skills-center"
cd "$REPO"

echo "=== 推送技能到 Gitee ==="
git add -A
git commit -m "update skills: $(date '+%Y-%m-%d %H:%M')" || echo "没有新内容"
git push origin master

echo "✓ 已推送到 Gitee"
