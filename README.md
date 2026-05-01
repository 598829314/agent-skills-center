# Agent Skills Center

多 Agent 统技能源仓库，支持 Claude Code/Cowork、Codex、Hermes、OpenClaw、Cherry Studio。

## 目录结构

```
agent-skills-center/
├── skills/                    # 技能源文件
│   ├── ncmdump/              # 网易云音乐解密
│   │   ├── SKILL.md
│   │   ├── ncmdump.py
│   │   └── README.md
│   └── .../                  # 更多技能
├── profiles/                  # 各 Agent 配置
│   ├── codex/
│   ├── hermes/
│   ├── openclaw/
│   └── cherry-studio/
├── scripts/                   # 同步脚本
│   ├── sync-in.sh           # 从 Gitee 拉取
│   ├── push-out.sh          # 推送到 Gitee
│   └── install-links.sh     # 创建符号链接
└── README.md
```

## 快速开始

```bash
# 1. 克隆仓库
git clone https://gitee.com/gengwenhao111/agent-skills-center.git ~/.agents/skills-center

# 2. 同步到本地
~/.agents/skills-center/scripts/sync-in.sh

# 3. 添加新技能
cp 新技能/ ~/.agents/skills-center/skills/新技能名/
~/.agents/skills-center/scripts/push-out.sh
```

## 各 Agent 集成

| Agent | 同步方式 |
|-------|----------|
| Claude Code / Cowork | ~/.claude/skills |
| Codex | 读 AGENTS.md + ~/.agents/skills |
| Hermes | external_dirs: ~/.agents/skills |
| OpenClaw | system-prompt.md 索引 |
| Cherry Studio | 导入知识库 |

## 技能列表

- **ncmdump**: 网易云音乐 NCM 文件解密

## 添加新技能

1. 在 `skills/` 下创建目录
2. 添加 `SKILL.md`（必须）和其他文件
3. 运行 `scripts/push-out.sh` 推送
