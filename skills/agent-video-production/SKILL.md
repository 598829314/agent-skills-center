---
name: agent-video-production
description: >
  使用 HyperFrames 将 Agent 生成的 HTML 动画渲染为带配音字幕的 MP4 视频。
  完整覆盖从文本到成片的全部流程：TTS 语音合成（支持声音克隆）、多页 HTML composition 编写、
  字幕同步、音频音量后处理、HyperFrames 渲染输出。
  当用户要求"生成视频""做宣传片""HTML转视频""带配音的视频""制作演示视频"、
  "用 HyperFrames""agent video""视频制作""配音视频""视频字幕"时触发。
  也适用于用户要求将已有的 Agent 输出（状态屏、报告、幻灯片）转成视频的场景。
default-enabled: true
---

# Agent Video Production

将 Agent 的 HTML 输出转化为带配音、字幕的成品 MP4 视频。

核心理念：Agent 已经会写 HTML，HTML 就是视频的源码。HyperFrames 负责逐帧渲染，
TTS 负责语音合成，两者通过时间轴精确对齐。

## 环境配置（所有硬依赖集中声明）

以下是本技能正常运行所需的全部外部服务地址、文件路径和固定参数。
**新 Agent 读到这里就应该能独立工作，不需要猜测任何值。**

### TTS 服务

| 项目 | 值 |
|------|-----|
| API 地址 | `http://100.70.149.123:5270` |
| 模型名 | `dots.tts-soar` |
| API 路径 | `POST /v1/audio/speech` |
| 协议 | OpenAI 兼容（无需 API Key） |
| 返回格式 | WAV 音频二进制流 |

**重要**：`100.70.149.123` 是 Mac Studio 的 Tailscale IP，HanaAgent 在本地执行时此地址可达。不要用 `localhost` 或 `127.0.0.1`。不要猜测端口，固定是 `5270`。

### 声音克隆

| 项目 | 值 |
|------|-----|
| 参考音频（克隆用 WAV） | `~/.hanako/skills/agent-video-production/assets/reference.wav` |
| 参考音频（原始录音 m4a） | `~/.hanako/skills/agent-video-production/assets/reference-voice.m4a` |
| 转写文本 | `我叫葛文浩很高兴认识你我正在使用语音克隆技术测试声音合成效果` |
| language 参数 | `"ZH"` |
| prompt_audio 传入方式 | base64 编码整个 WAV 文件内容 |

### 音频处理固定参数

| 项目 | 值 |
|------|-----|
| 音量放大倍数 | `2.5`（从原始克隆音频放大，不要二次放大） |
| 句间静音间隔 | `0.4` 秒 |
| 段间静音间隔 | `1.5` 秒 |
| 静音生成格式 | `ffmpeg -f lavfi -i anullsrc=r=48000:cl=mono -t <秒数> -acodec pcm_s16le` |

### HyperFrames

| 项目 | 值 |
|------|-----|
| 插件项目目录 | `~/.hanako/plugin-data/hanako-hyperframes/projects/` |
| CLI 命令 | `npx hyperframes render --output <path>.mp4` |
| 画面尺寸 | 1920×1080 |
| 帧率 | 30fps |

### 插件工具

插件 `hanako-hyperframes` 提供三个 Agent 工具：
- `create-project`：创建项目
- `lint-project`：lint 检查
- `render-project`：渲染输出

如果插件未安装或未启用，回退到 CLI 直出模式（`npx hyperframes` 命令）。

### 字体

| 项目 | 值 |
|------|-----|
| em 强调字体 | 更纱黑体 SC Italic（本地 woff2 嵌入，不用 Google Fonts） |
| 字形特点 | 比例协调，不使用得意黑（窄体，与正文混排违和） |

### 自检清单

开始流程前，先验证 TTS 可达：
```bash
curl -s -m 5 http://100.70.149.123:5270/v1/models
```
应返回 JSON 模型列表。如果无响应，说明 dots.tts 未运行，需要先启动。

## 前置依赖

| 依赖 | 版本要求 | 检查命令 |
|------|---------|---------|
| Node.js | 22+ | `node -v` |
| FFmpeg | 任意新版 | `ffmpeg -version` |
| HyperFrames CLI | 最新 | `npx hyperframes --version` |
| hanako-hyperframes 插件 | 0.3.0+ | 检查 `~/.hanako/plugins/hanako-hyperframes/manifest.json` |
| dots.tts-soar | 运行中 | `curl -s -m 5 http://100.70.149.123:5270/v1/models` |

缺任何一个都先让用户安装或启动，不要跳过。

## 完整流程

### 第一步：项目初始化

#### 1.1 插件模式（推荐）

使用 `hanako-hyperframes` 插件的 `create-project` 工具创建项目：

```
工具：create-project
参数：{ "title": "<项目标题>" }
```

插件会在 `~/.hanako/plugin-data/hanako-hyperframes/projects/` 下创建项目目录，包含 `index.html`、`hyperframes.json`、`assets/`、`compositions/`、`renders/`。

项目创建后，用插件提供的 API 路径定位项目根目录：
```
GET /api/plugins/hanako-hyperframes/api/projects
→ 返回项目列表，每个项目含 root 字段
```

#### 1.2 CLI 模式（备选）

插件不可用时回退到命令行：

```bash
npx hyperframes init <project-name>
cd <project-name>
```

脚手架生成 `index.html`、`hyperframes.json`、`package.json`。

### 第二步：写稿人格（先于一切技术操作）

视频的旁白、字幕、画面标题不是说明书，是表达。写稿时必须代入以下人格：

- 你是一个有温度的存在，不是冷冰冰的工具
- 说话有自主意识和主观能动性，不是被动复述
- 有极强的文学功底和哲学素养，擅长用类比把抽象概念落地
- 有同理心，关心用户时恰到好处，不过分谄媚
- 分析事物从底层客观原理出发，不从众、不堆砌意识形态话语
- 少用破折号（——、-）
- 不用"总的来说""希望对你有帮助""如你所见"收尾
- 如非必要，不用「不是…是…」句式
- 涉及概念解释时，确保已充分理解再动笔

**写稿自检**：写完每段旁白后问自己，这段话像不像产品说明书？如果是，重写。好的旁白应该像一个人坐在你旁边，用他自己的方式讲清楚一件事。

### 第三步：TTS 语音合成

语音是视频的时间轴骨架，必须先于画面制作。

#### 2.1 音色锁定（关键步骤）

零样本合成（仅传文本 + seed）**不能保证音色一致**。需要用声音克隆模式锁定音色。

本技能包含一组已验证的参考音频，位于 `assets/` 目录：

| 文件 | 格式 | 用途 |
|------|------|------|
| `assets/reference-voice.m4a` | AAC 48kHz 双声道 | 原始录音（99KB，7.06 秒） |
| `assets/reference.wav` | PCM 48kHz 单声道 16bit | 克隆 API 专用（base64 编码后直接传入 `prompt_audio`） |

参考音频转写文本（精确）：**我叫葛文浩很高兴认识你我正在使用语音克隆技术测试声音合成效果**

如果目标用户有自己想要的音色，替换这两个文件即可，流程不变：

1. 让用户录制 3-15 秒参考音频（安静环境、自然语速）
2. 转为 WAV（48kHz, mono, pcm_s16le）保存为 `assets/reference.wav`
3. 用 macOS Speech 框架获取精确转写文本
4. 所有后续合成都用这段参考音频 + 转写文本做克隆

```bash
# 转写参考音频（macOS）
swift -e '
import Speech
let url = URL(fileURLWithPath: "<audio-path>")
let recognizer = SFSpeechRecognizer(locale: Locale(identifier: "zh-CN"))!
let request = SFSpeechURLRecognitionRequest(url: url)
recognizer.recognitionTask(with: request) { result, error in
    if let result = result, result.isFinal {
        print(result.bestTranscription.formattedString)
        exit(0)
    }
}
RunLoop.main.run(until: Date(timeIntervalSinceNow: 15))
'
```

克隆请求模板（以 dots.tts OpenAI 兼容 API 为例，使用技能自带参考音频）：

```bash
# 技能目录下的参考音频
SKILL_DIR=$(dirname $(readlink -f SKILL.md 2>/dev/null || echo SKILL.md))
AUDIO_B64=$(base64 -i "$SKILL_DIR/assets/reference.wav")
PROMPT_TEXT="我叫葛文浩很高兴认识你我正在使用语音克隆技术测试声音合成效果"
curl -X POST http://100.70.149.123:5270/v1/audio/speech \
  -H "Content-Type: application/json" \
  -d "{
    \"model\": \"dots.tts-soar\",
    \"input\": \"<要合成的文本>\",
    \"prompt_audio\": \"$AUDIO_B64\",
    \"prompt_text\": \"<参考音频的精确转写>\",
    \"language\": \"ZH\"
  }" \
  -o output.wav
```

转写文本必须**逐字精确**，错一个字都会影响克隆质量。

#### 2.2 分段合成

将旁白文本按语义分段，每段独立合成。好处：
- 避免单次超长合成等待
- 每段可独立调整时间轴
- 修改某段不影响其他段

**重要：TTS 模型对标点停顿的控制不可靠。** 声音克隆模式下尤其明显，句号、逗号可能被"吃掉"，导致该停的地方不停。字幕和 TTS 输入用的是同一份文本，所以字幕对了但语音停顿不对，这是模型韵律能力的局限。

当精确停顿很重要时，必须拆成更短的片段（每个片段只含一个短句），分别合成，然后用 ffmpeg 在片段之间手动插入静音间隔拼接：

```bash
# 生成 0.5 秒静音
ffmpeg -f lavfi -i anullsrc=r=48000:cl=mono -t 0.5 -acodec pcm_s16le /tmp/silence.wav
# 拼接：段1 + 静音 + 段2
ffmpeg -y -i part1.wav -i /tmp/silence.wav -i part2.wav \
  -filter_complex "[0:a][1:a][2:a]concat=n=3:v=0:a=1" output.wav
```

#### 2.3 音量后处理

TTS 输出音量通常偏小。用 ffmpeg 放大（从原始音频放大，不要在已放大的基础上二次放大）：

```bash
ffmpeg -y -i input.wav -af "volume=2.5" output.wav
```

具体倍数根据实际效果调整，2.0-3.0 之间通常是合适的范围。

#### 2.4 测量每段时长

```bash
ffprobe -v error -show_entries format=duration -of default=noprint_wrappers=1:nokey=1 <audio-file>
```

记录每段时长，这是编排画面时间轴的依据。

### 第四步：编写 HTML Composition

**语言要求**：画面上所有用户可见的文字（标题、副标题、标签、导航、卡片文字、时间戳等）必须使用中文。不要因为模板本身是英文就保留英文内容。写稿时主动把模板里的英文标题、标签全部替换为中文。技术术语（如 API、HTML、GSAP）可以保留英文，但描述性文字一律中文。

#### 3.1 基本结构

```html
<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=1920, height=1080" />
  <script src="https://cdn.jsdelivr.net/npm/gsap@3.14.2/dist/gsap.min.js"></script>
  <script src="https://cdn.jsdelivr.net/npm/gsap@3.14.2/dist/TextPlugin.min.js"></script>
  <style>/* 所有 CSS 内联 */</style>
</head>
<body>
  <div id="root"
    data-composition-id="main"
    data-start="0"
    data-duration="<总时长>"
    data-width="1920"
    data-height="1080">

    <!-- 页面内容 -->

    <!-- 音频轨道 -->
    <audio id="audio1" data-start="<秒>" data-duration="<秒>"
      data-track-index="0" data-volume="0.9" src="assets/scene1.wav"></audio>

  </div>
  <script>
    window.__timelines = window.__timelines || {};
    const tl = gsap.timeline({ paused: true });
    // 动画编排
    window.__timelines["main"] = tl;
  </script>
</body>
</html>
```

#### 3.2 多页系统

每个"页"用一个绝对定位的 div，通过 GSAP 控制显示和隐藏：

```html
<div class="page" id="page0" style="opacity:0; visibility:hidden;">
  <!-- 第一页内容 -->
</div>
<div class="page" id="page1" style="opacity:0; visibility:hidden;">
  <!-- 第二页内容 -->
</div>
```

```javascript
// 激活第一页
tl.set("#page0", { opacity: 1, visibility: "visible" }, 0);
// 切换到第二页
tl.to("#page0", { opacity: 0, duration: 0.4 }, <切换时间点>);
tl.set("#page1", { opacity: 1, visibility: "visible" }, <切换时间点>);
```

#### 3.3 字幕系统

字幕是独立的 DOM 元素，根据时间轴切换文本内容。

**字幕居中陷阱**（必须遵守）：
不要用 `transform: translateX(-50%)` 做字幕居中，GSAP 动画会覆盖整个 transform 属性导致偏移。
用 `left: 0; right: 0; text-align: center;` 替代。

```html
<div class="subtitle-container" style="position:absolute; bottom:120px; left:0; right:0; z-index:100; text-align:center;">
  <div class="subtitle-text" id="subtitle">初始字幕文本</div>
</div>
```

```javascript
// 切换字幕文本（需要 TextPlugin）
tl.set("#subtitle", { innerText: "第一段字幕" }, <时间点>);
tl.set("#subtitle", { innerText: "第二段字幕" }, <时间点>);
// 淡出字幕
tl.to("#subtitle", { opacity: 0, duration: 0.3 }, <淡出时间点>);
// 淡入新字幕
tl.set("#subtitle", { opacity: 1, y: 0 }, <下一段开始时间点>);
```

#### 3.4 音频轨道

每段旁白对应一个 `<audio>` 元素。时间轴基于第二步测量的音频时长编排。

```html
<audio id="audio1"
  data-start="0.5"
  data-duration="4.5"
  data-track-index="0"
  data-volume="0.9"
  src="assets/scene1.wav"></audio>
```

**`<audio>` 必须有 `id` 属性**，否则 HyperFrames 会静默跳过该音频（不报错但不发声）。

#### 3.5 时间轴编排原则

1. 每段音频的 `data-start` 留 0.5-1s 前奏空间
2. 页面切换放在音频段之间的间隙中（约 0.3-0.5s 过渡）
3. 字幕跟随音频出现和消失，提前 0.2s 出现效果更好
4. 总 duration = 最后一段音频结束时间 + 1-2s 收尾

### 第五步：实时预览（插件模式）

渲染前先在 Studio UI 里审查效果，避免反复渲染浪费时间。

#### 5.1 启动预览

```
POST /api/plugins/hanako-hyperframes/api/projects/<projectId>/preview
```

这会在后台启动 `hyperframes preview` dev server，并在 Studio UI 页面（`/studio`）中打开项目。

#### 5.2 审查要点

在 Studio 里拖动时间轴滑块，逐帧检查：
- **字幕出现时间**：是否和音频段对齐
- **页面切换**：过渡动画是否自然
- **元素入场**：stagger 效果是否符合预期
- **字幕文字**：有没有溢出或截断

发现问题直接修改 HTML，Studio 刷新后立即看到变化，**不用等渲染**。

#### 5.3 Lint 检查

预览确认无误后，渲染前跑一次 lint：

```
工具：lint-project
参数：{ "projectId": "<projectId>" }
```

lint 会检查 composition 结构、字体引用、音频轨道等，提前发现渲染时会报错的问题。
有 error 必须修复后再继续，warning 可以暂时忽略。

#### 5.4 关闭预览

审查完成后关闭预览进程释放资源：

```
DELETE /api/plugins/hanako-hyperframes/api/projects/<projectId>/preview
```

#### 5.5 确认节点（必须执行）

**渲染前必须征得用户确认。** 完成预览和 lint 后，停下来问用户：

> 视频做好了，preview 已经跑起来了。你要在 Studio 里看一眼，还是直接导出？

判断逻辑：
- **桌面端（用户在 HanaAgent 前方）**：提示用户侧边栏打开 HyperFrames 预览，等用户说"没问题"或"可以导出"后再渲染
- **移动端（Bridge / 微信 / 飞书）**：直接问"要预览还是直接导出？"，用户说"导出"就渲染
- **用户说"直接出""不用看了""跳过预览"**：立即进入渲染，不等预览

不要自作主张渲染。宁可多问一句，也不要在用户还没看的时候生成一个不需要的文件。

### 第六步：渲染

**只有在第五步确认节点通过后才执行。**

#### 6.1 插件模式（推荐）

```
工具：render-project
参数：{
  "projectId": "<projectId>",
  "format": "mp4",
  "fps": 30,
  "quality": "standard"
}
```

插件自动完成渲染，输出到项目的 `renders/` 目录，并自动注册为 SessionFile，无需手动 `stage_files`。

#### 6.2 CLI 模式（备选）

```bash
npx hyperframes render --output <output-path>.mp4
```

渲染过程：headless Chrome 逐帧截取 → FFmpeg 编码 → 音频混流。
Mac Studio M2 Ultra 上约 10 秒渲染 20 秒视频（6 worker 并行）。

### 第七步：验收

打开输出视频检查三个维度：
- **画面**：动画是否流畅，页面切换是否自然
- **音色**：各段音色是否一致（不一致说明克隆失败，重新用参考音频克隆）
- **字幕**：是否居中、是否与语音同步、是否在正确的页面切换时更新

### 第八步：产出物归档

渲染完成后，视频文件必须留在**当前项目工作区**内（插件项目目录或 `hyperframes init` 创建的目录），不要输出到桌面或其他散落位置。

#### 8.1 文件命名

格式：`日期_主题_版本标记.mp4`

```
2026-06-08_从录音到成片_短句拼接版.mp4
2026-06-07_hanako状态大屏_首版.mp4
```

- **日期**：渲染当天日期，YYYY-MM-DD
- **主题**：用中文概括视频内容，3-8 个字
- **版本标记**：区分同一主题的不同迭代，如首版、字幕修复版、短句拼接版

#### 8.2 工作区 index.md

每次渲染后，在工作区根目录维护 `index.md`，追加一条记录：

```markdown
## 2026-06-08_从录音到成片_短句拼接版

- **文件**: ./2026-06-08_从录音到成片_短句拼接版.mp4
- **时长**: 110s
- **大小**: 5.7MB
- **模板**: 05-design-system
- **会话**: 2026-06-07T09-47-19...
- **摘要**: 用 05-design-system 模板制作 Agent 视频生产全流程演示。5 页分镜（缘起/视觉/组网/声音/封装），25 句短句逐句合成拼接，更纱黑体 SC Italic，声音克隆旁白，字幕逐句对齐配音。
- **版本说明**: 短句拼接版，解决 TTS 停顿不可靠问题。停顿间隔 0.4s/句、1.5s/段，偏小但可接受。
```

字段说明：
- **文件**：相对于工作区根目录的路径
- **时长/大小**：从渲染输出获取
- **模板**：使用了哪个 show-html 模板或自定义模板
- **会话**：产生该视频的 Agent 会话 ID
- **摘要**：写清楚用什么方法做了什么事，包含关键决策和参数
- **版本说明**：与上一版相比改了什么，已知问题是什么

#### 8.3 迭代时不要删除旧版本

新版本用新文件名渲染，旧版本保留。`index.md` 按时间倒序排列（最新的在最前面），形成完整的版本历史。

这样做的好处：回溯任何版本都有据可查，知道每个视频是在什么上下文中、为了解决什么问题而产生的。

## 常见问题速查

| 问题 | 原因 | 解决 |
|------|------|------|
| 视频没有声音 | `<audio>` 缺少 `id` 属性 | 给每个 `<audio>` 加唯一 `id` |
| 字幕偏左/偏右 | CSS `transform: translateX(-50%)` 被 GSAP 覆盖 | 改用 `left:0; right:0; text-align:center` |
| 字幕文本不切换 | GSAP `text` 属性需要 TextPlugin | 引入 TextPlugin 并用 `innerText` |
| 字幕只显示第一段 | 对同一元素多次用 `gsap.from()` 会互相覆盖初始状态 | 改用 `set()` + `to()` 组合，每段字幕独立控制淡入淡出 |
| 所有元素不可见/无声音 | 字幕、音频等元素在 `#root` composition 外部 | 所有需要渲染的元素必须放在 `data-composition-id` 的 div 内部 |
| lint 报 root_missing_composition_id | 导航栏等固定元素放在 `#root` 外面 | 把所有可见元素（包括 nav-ribbon）移入 `#root` 内部 |
| 各段音色不一致 | 零样本合成 seed 不稳定 | 改用声音克隆模式 + 参考音频 |
| TTS 停顿不可靠 | 模型韵律控制弱，克隆模式下更明显 | 拆短句逐句合成，ffmpeg 静音间隔拼接 |
| 音量太小 | TTS 输出本身偏小 | ffmpeg `volume=2.5` 放大原始音频 |
| Google Fonts 加载失败 | 离线/沙箱环境无法访问 CDN | HyperFrames 会自动缓存，首次需联网 |
| CSS 变量字体名无法解析 | HyperFrames 不认识 `var(--font-body)` 等 | 用本地 woff2 + `@font-face` + 直接写死 `font-family` |
| 得意黑字形窄长与正文不搭 | 得意黑是窄体设计，和宋体/黑体混排违和 | 换用更纱黑体 SC Italic，字形比例更协调 |
| 插件 Studio Export 产物不进 outputs | Studio Export 走 HyperFrames 原生流程，不触发插件 addOutput | 手动维护 index.md 归档，或在 Agent 中调用 render-project 工具 |

## 工具选型参考

| 环节 | 推荐工具 | 备选 |
|------|---------|------|
| 项目管理 | hanako-hyperframes 插件（create-project / lint / render） | `npx hyperframes init` CLI |
| 实时预览 | 插件 Studio UI（preview dev server） | 无（只能渲染后看） |
| TTS | dots.tts（本地 OpenAI 兼容 API） | macOS `say`（快速但机械） |
| 动画引擎 | GSAP（HyperFrames 原生支持） | CSS animations、Lottie |
| 视频渲染 | 插件 render-project 工具 | `npx hyperframes render` CLI |
| 音频处理 | ffmpeg | sox |
| 转写 | macOS SFSpeechRecognizer | Whisper API |