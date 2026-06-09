---
name: rmtpt-export
description: "从 RMTPT 新源融媒体系统导出已投稿件内容到本地文件。列出条目让用户选择，逐条抓取标题和正文，保存为 txt。
  MANDATORY TRIGGERS: 导出稿件, 抓取稿件, 批量导出, 导出RMTPT, export articles
  Triggers: 抓内容, 导出内容, RMTPT导出, 保存稿件到本地, 批量抓取, 导出来, 抓下来, export RMTPT"
default-enabled: false
---

# RMTPT 投稿批量导出

从「我的投稿」列表导出用户选定稿件的标题、正文和投稿人，保存到本地 txt。

## 核心原则

| 不要这样 | 要这样 |
|---------|--------|
| `sleep(3)` 硬等 | 等页面上**特定元素**出现 |
| 一次失败就放弃 | 判断原因，重试或回退 |
| 代码堆在 SKILL.md | 调 scripts/ 里的脚本 |

---

## 目录结构

```
~/.hanako/skills/rmtpt-export/
│
├── SKILL.md                    ← 本文件
└── scripts/
    ├── cdp_connect.py           ← 共用核心工具（ln -s 到 rmtpt-publish）
    └── rmtpt_export.py          ← 导出主流程
```

---

## 运行方式

AI agent 读 SKILL.md 了解流程 → 调 `rmtpt_export.py` → 给用户展示列表 → 等用户选序号 → 调脚本抓取 → 交付文件。

---

## 全流程

### 第一步：连接 Chrome 并登录

#### 做什么
连接端口 9333 的 Chrome，如有必要则登录耿文浩账号。

#### 调什么脚本
`rmtpt_export.py` 内部调用 `cdp_connect.py`

#### 等什么
- [ ] Chrome 端口响应（不然就启动）
- [ ] 导航到 RMTPT 后，首页菜单卡片出现（`li.m-icli-card-pane`）
- [ ] 如果在登录页，填密码点登录，等首页菜单出现

#### 可能出什么问题
| 问题 | 怎么办 |
|------|--------|
| Chrome 端口无响应 | 启动 Chrome（复用 rmtpt-publish 的启动参数） |
| 登录后没跳到首页 | 检查密码是否正确，重新登录 |
| 登录页不断刷新 | 关掉所有标签页重新导航 |

---

### 第二步：导航到我的投稿

#### 做什么
进入投稿库 → 我的投稿列表。

#### 调什么脚本
`rmtpt_export.py` 内部处理

#### 操作方式
直接用 hash 导航（比点击菜单更可靠）：
```
location.hash = '#/manuscript/contributionLibrary/mine/myContributionList'
```

#### 等什么
- [ ] URL 包含 `myContributionList`
- [ ] 页面中出现"投稿人"或"标题"等列表列头

#### 可能出什么问题
| 问题 | 怎么办 |
|------|--------|
| hash 导航后列表不加载 | 执行 `location.reload()` 刷新 |
| 页面报路由不存在 | 去掉后缀，用 `location.hash = '#/manuscript/contributionLibrary/mine/myContributionList'` |

---

### 第三步：解析列表，展示给用户

#### 做什么
从页面文本中解析出每条稿件的：序号、标题、投稿人、稿件状态、投稿状态、创建时间。

**注意**：投稿人信息只在列表行中有，预览弹窗里没有。所以必须先抓列表数据。

#### 调什么脚本
`rmtpt_export.py` 内部解析

#### 怎么抓
取 `document.body.innerText` 全文，按行解析。每一行是一条稿件的数据。

#### 给用户展示
```
序号 1 | 陈巍 王文鹏 | 阜康公司：检修赋能强根基
       | 未阅 / 已投稿 / 2026-06-09

序号 2 | 张字健 | 阜康公司：精准赋能强实操
       | 未阅 / 已投稿 / 2026-06-05
```

#### 等什么
- [ ] **用户回复序号**（可多选，用逗号分隔）

#### 可能出什么问题
| 问题 | 怎么办 |
|------|--------|
| 列表为空 | 检查是否真的在我的投稿页面 |
| 解析出的数据不对齐 | 用完整表格文本人工核对行结构 |

---

### 第四步：逐条点击预览，抓取正文

#### 做什么
按用户选定的序号，逐条点击"预览"按钮，从弹窗 iframe 中抓取标题和正文。

#### 调什么脚本
`rmtpt_export.py` 内部处理。每条的操作逻辑：

**4.1 点击预览**
- 在页面上找到第 N 个可见的"预览"按钮（`a.layui-btn-opt`，文本=预览）
- 用 CDP `mouseClick` 点击

**4.2 等弹窗出现**
- **等什么**：`iframe[id^="layui-layer-iframe"]` 出现
- 超时10秒则重试一次

**4.3 从 iframe 抓内容**
- 取 `iframe.contentDocument.body.innerText`
- 跳过开头UI行（"PC端""手机端""iPad端"）
- 第一行是标题，后续是正文，遇到"阅读"行停止
- **验证**：正文不为空，否则重试（最多3次，每次多等2秒）

**4.4 关闭弹窗**
- `layui.layer.closeAll()`
- **等什么**：弹窗 iframe 消失

**4.5 重复** 下一条

#### 等什么
- [ ] 所有选中的稿件抓取完成

#### 可能出什么问题
| 问题 | 怎么办 |
|------|--------|
| 预览弹窗没出现 | 检查 layui Layer 有没有被遮住，重新点击 |
| 弹窗内容为空 | 多等几秒，或重试点击 |
| 点击预览没反应 | 用 CDP `Input.dispatchMouseEvent` 代替 JS click |
| 某条抓取失败 | 跳过，继续下一条，最后提示用户 |

---

### 第五步：写入并交付 txt

#### 做什么
将抓取的内容写入本地 txt 文件，每条用60个等号分隔。

格式：
```
============================================================
标题：xxx
投稿人：xxx
正文：
xxxxx
============================================================
```

#### 等什么
- [ ] 文件写入完成

#### 交付
用 `stage_files` 把文件发给用户。

---

## Chrome 状态检查

与 rmtpt-publish 共用同一个 Chrome 实例（端口 9333）。

| 检查 | 方法 | 解决 |
|------|------|------|
| Chrome 是否活着 | `curl localhost:9333/json/version` | 启动 Chrome |
| 是否在 RMTPT | URL 是否包含 rmtpt | 导航到 RMTPT |
| 是否在登录页 | 是否有 input[name=userName] | 自动登录 |
| 是不是 Gemini | URL 包含 gemini.google.com | 关闭标签页重新建 |
