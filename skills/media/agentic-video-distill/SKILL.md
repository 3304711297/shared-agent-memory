---
name: agentic-video-distill
description: "视频提炼/分析录屏时必用。当前模型原生视听一体优先，Whisper按需辅助。仅用户明确强调云端时走外部脚本。Use when analyzing videos."
version: 1.2.0
author: "Hermes & ZCode Dual-Agent Framework"
license: MIT
platforms: [linux, macos, windows]
metadata:
  tags: [video-understanding, multimodal, gemini-agentic, whisper, dual-track-verification, bilibili, youtube, distillation]
  related_skills: [bilibili-content, youtube-content, whisper, cangjie-distill]
---

# Agentic Video Distill (视频高密度蒸馏与原生视听解析)

基于当前会话原生多模态视频分析（`video_analyze`）与按需 **Whisper** 辅助架构，实现对长视频、技术录屏、主板 UEFI/BIOS 操作教程以及公开网络视频的极限低 Token、零幻觉、高精度结构化蒸馏。

## 核心设计原则与架构演进（2026-10 升级）

1. **统一走当前会话插件原生视频处理指令，严禁盲目调用外部云端脚本**：
   - **痛点与反思**：早期设计的外部云端子脚本/后台代理路线（如 `agentic-video-cpa.py` / `distill_openrouter.py` 以及已废弃的 Google AI Studio 直连脚本 `distill.py`），不仅增加环境检查、跨进程传输与额外 Token 消耗，还引入鉴权与网络抖动故障点。
   - **最新铁律（2026-12-02 统一规范）**：**统一走 magpie 当前 Antigravity 插件规定的视频处理链路（不固定具体模型）**——优先尝试在当前会话调用 `video_analyze`；若当前桥接（`magpie-agy-bridge`）不支持 `video_url` block，立即改用 `ffmpeg` 抽 `2x2` 接触表走 `vision_analyze`（带内嵌字幕与 PPT 时可直接完整读取）。Google AI Studio API 已彻底停用并从本技能与规范中移除。
2. **原生视听一体优先，杜绝无谓的音频二次分析（Whisper 按需辅助）**：
   - **底层机理**：支持 `video_url` 的多模态大模型在通过 `video_analyze` 接收 MP4 容器时，原生在注意力层同时处理视频画面帧与内嵌音频轨；而在走 `magpie-agy-bridge` 抽 `2x2` 接触表走 `vision_analyze` 时，有字幕的视频也可直接从画面读取全部字幕与 PPT，无需额外跑 Whisper；
   - **拒绝盲目二次提取**：若当前模型已具备原生音视频能力，**严禁无条件机械执行 ffmpeg 提取 WAV + Whisper 二次转录**。避免在本地未配置 Whisper 时引发报错阻塞，更避免同一段音频被重复分析消耗成倍的算力与上下文 Token；
   - **Whisper 的精准适用场景（按需介入）**：
     - **纯视觉降级路**：当主模型不支持视频输入，回退到抽帧拼图/接触表（`vision_analyze`）纯画面路线时，画面完全缺失音频，此时必须结合 Whisper 提取音频作为听觉轨道补充；
     - **生僻术语存疑**：原片背景音乐嘈杂、发音模糊或涉及极其特殊的专有硬件缩写需要文字逐字确认时，按需调用 Whisper 交叉核对。

---

## When to Use

- 用户发送或指定本地视频文件路径（`.mp4`, `.mkv` 等）、B 站视频（BV 号/链接）或公开 YouTube URL；
- 需要从视频中精准提取**屏幕画面证据**（如 UEFI/BIOS 菜单层级路径、拓扑结构图、代码 12 等设备管理器报错、性能跑分曲线）；
- 需要将长视频/技术演讲高保真转化为 Markdown 学习笔记或供 `cangjie-distill` 提取方法论；
- **执行原则**：直接使用当前会话模型 `video_analyze` 原生视听解析，必要时按需辅助 Whisper。

---

## 路线选择（先看这张表，再动手）

**铁律：未明确强调云端时，坚决优先走「当前会话原生视听一体」路线。**

| 优先级 | 路线 | 适用条件 | 操作流程 / 命令 |
|---|---|---|---|
| **① 首选（默认）** | **当前会话插件链路（`video_analyze` / `vision_analyze`）** | **默认必走**（magpie Antigravity 插件当前主模型，不固定具体模型） | 优先 `video_analyze`；若桥接不支持 `video_url`，用 `ffmpeg` 抽 `2x2` 接触表走 `vision_analyze` |
| ② 辅助 | **纯视觉抽帧 + Whisper 辅助补齐** | 仅在纯视觉模型（无音频能力）或生僻词疑难核对时 | 1. 接触表抽帧 `vision_analyze`<br>2. `ffmpeg` 提取音频 $\to$ `whisper` 文本补充 |
| ③ 备选 | **cpa 端点工具集路线** | 仅在当前主模型不支持视频输入（报「内容已被过滤」）或用户明确指定 cpa 时 | `python scripts/agentic-video-cpa.py <视频>` |
| ④ 备选 | **OpenRouter 免费切片路线** | 用户显式指定 OpenRouter 渠道或配额告急时 | `python scripts/distill_openrouter.py <视频>` |

### `video_analyze` 的失效模式（本机实测）

`video_analyze` 把视频交给**主聊天模型链路**，而非 `auxiliary.vision`。当主模型不支持视频输入（如返回「当前模型不支持视频输入，视频内容已被过滤」），或经 `magpie-agy-bridge` 时返回 `agy bridge: a content block of type "video_url" is not supported`（HTTP 400），**不要重试 `video_analyze`**——`vision_analyze` 走图片链路仍完全可用，对带字幕/PPT 的视频直接用 `ffmpeg -vf "fps=1/12,scale=960:-1,tile=2x2"` 抽 `2x2` 接触表走 `vision_analyze` 即可完整提取（无字幕时按需辅以 Whisper）。**这与图片不同**——`vision_analyze` 能正常看图，所以「图片能看」不代表「`video_url` 能过」，不要据此误判工具坏了。

**两层闸门，按顺序排查（2026-11-04 实测）**：

1. **体积闸（上游，不是网关配置）**：报 `413 request body size (N bytes) exceeds limit of 16777216 bytes`。16 MiB 是**上游 provider** 的硬限制，改 Hermes/网关的 50MB 上限**不生效**。视频走 base64 会膨胀 `4/3`，所以原文件必须 **≤ 12.5 MB** 才进得去；12.9 MB 的 360p 片压到 6 MB 即可通过。压法：`ffmpeg -i in.mp4 -c:v libx264 -preset veryfast -crf 32 -maxrate 110k -bufsize 220k -c:a aac -b:a 32k -ar 22050 -ac 1 out.mp4`。
2. **模态闸（主模型）**：体积过了仍回「当前模型不支持视频解析」——这时别再折腾编码，直接走下面的 cpa 路线。

> ⚠️ **cpa 脚本里的 `Authorization: Bearer <key>` 在 terminal 输出里会被脱敏成 `***`**：用 `search_files` 或 `read_file` 看到 `***` 是 Hermes 的密钥脱敏，不是文件坏了、也不是占位符。**不要因此去改脚本**（改了反而破坏）；直接用 `curl -s -o /dev/null -w "%{http_code}" http://127.0.0.1:18080/v1/models` 确认端点活着（返回 401 也算活着，说明鉴权生效），然后直接跑。

### 交叉验证环节的 `vision_analyze` 超时与 cpa 长跑（2026-11-11 实测）

`vision_analyze` 走 `auxiliary.vision`，与 cpa 端点不是同一条链路。在 cpa 长跑（8 轮 × 12.7 MB base64）刚结束后，`vision_analyze` 曾对同一批帧连续 5 次 120s 超时，连 360px 缩小图也一样——属外部 provider 拥塞，不是图片体积问题。**不要在同一张图上反复重试**：换一条独立链路，用 cpa 端点的**另一个模型**（如 `gemini-3-flash`，区别于主分析用的 `gemini-3.8-flash-high`）对裁剪图做单次逐字取证，26s 即可返回。这既满足「不同模型独立复核」的消差要求，又绕开故障链路。

另两条实测成本：
- cpa 主分析**每轮都重传整段 base64 视频**，8 轮工具调用实测约 11 分钟；前台 `terminal` 跑会撞 420s 上限被 kill 且零输出。**首次就以后台进程启动**（`terminal(background=True)` + `process_manage(wait)`），并让 `--workdir` 落在 scratch 以便帧缓存复用与收尾清理。
- 交叉复核发现主分析结论中低分辨率小字（如「网络问题/丢包 0%/客户端每秒帧数 420」）未被独立确认时，在文档里标注「画面小字无法独立确认」即可，不要再开多轮裁切——收尾优先级高于无限复核。

### cpa 端点工具集路线（本机首选 fallback）

`scripts/agentic-video-cpa.py` 让本地反代端点（默认 `http://127.0.0.1:18080/v1`）的 `gemini-3.8-flash-high` **带着工具集自主分析**视频：模型自己决定抽哪一帧、放大哪块区域、要不要听音频。

```bash
python scripts/agentic-video-cpa.py "<视频路径>" -o "<输出.md>"
python scripts/agentic-video-cpa.py "<视频路径>" --question "这次点击触发了什么？" --budget 6
```

该端点实测同时具备**视频输入**与**工具调用**两项能力（`tool_calls` 正常返回）。

**三条设计要点，改脚本时勿删**：

1. **收敛纪律必须有**：不设预算上限时模型会无限次重复放大同一区域——实测 14 轮不收敛、上下文滚到 63 万 token，仍未给结论。脚本的 `TOOL_BUDGET`（默认 8）+ 只回带最近 `KEEP_RECENT_SETS`（3）组工具结果 + 强制每轮写「已确认」笔记，三件套共同保证第 5 轮左右收口。
2. **防幻觉锚点必须写进 SYSTEM**：低分辨率小字极易诱发先验填补。实测 `gemini-3-flash-preview` 分析本机录屏时，凭空编出 `GPT-4o` / `o1-preview` / `Llama 3.1 405B` / `0 / 2000` 等画面中**根本不存在**的 UI。SYSTEM 里必须显式禁止用常见 AI 界面先验去补全，并要求「小于 14px 的文字先放大再读」。
3. **交叉验证仍不可省**：即使模型声称「已放大核对」，低分辨率下不同轮次仍可能给出互相矛盾的具体读数（如鼠标移动方向、最右端图标形状）。交付前用 `vision_analyze` 对**原始帧的裁剪区域**独立复核关键结论，不要直接采信单一叙述。

### OpenRouter 免费多模态切片路线（Space Bunny / 视觉切片 fallback）

当用户显式要求**不调用云端 Gemini**、或 Gemini 路线配额耗尽/端点故障时，可切换至 OpenRouter 免费多模态模型（默认 `stealth/space-bunny-alpha`）：

```bash
python scripts/distill_openrouter.py "<视频路径>" -o "<输出.md>"
```

**实测三大避坑铁律与工程机理（2026-09-27 实测）：**

1. **`video_url` 全局余额门槛与 402 拦截**：
   - OpenRouter 对所有模型的 `video_url`（直传视频 base64/URL）设有硬性规则：**账户必须至少有 $1.00 余额**。即便模型本身单价为 0（如 space-bunny-alpha），免费层账户直传视频依然会直接抛出 `HTTPError 402: {"error":{"message":"This request requires at least $1.00 in balance for video","code":402}}`。
   - 此外，经由本地代理上传数兆 base64 视频容易发生 `WinError 10054` 连接重置。
   - **破局方案**：`image_url` 在 OpenRouter 免费模型上**完全零门槛免费**！脚本自动使用 ffmpeg 抽帧生成 3 张 3x4 (12 帧/张) 的紧凑时序接触表（Contact Sheet，每张仅约 100KB），通过 `image_url` 传入，彻底绕开 402 余额限制与大包断连。
2. **思考模型（Reasoning Models）参数三要素**：
   - 类似 `stealth/space-bunny-alpha` 这类自带深度思考的模型，默认 `reasoning_effort: max`；
   - 若设置了较小的 `max_tokens`（如 1500），思考 token 会耗尽全部预算导致最终 `content` 返回 `None`，引发脚本写入异常；
   - **必配参数**：显式指定 `"reasoning": {"effort": "low"}` 限制思考预算，并放宽 `"max_tokens": 4096`；解析响应时严格做 `content = msg.get("content") or ""` 空值保护。
3. **Hermes CLI 独立会话一键拉起**：
   - 若主会话模型不支持多模态，可通过 Hermes CLI 直接单次拉起 openrouterfree 供应商运行任务：
     ```bash
     hermes chat --provider openrouterfree -m stealth/space-bunny-alpha -q "请使用多模态能力分析本地切片..." --oneshot
     ```

---

## Operating Workflow (执行规程)

当用户提出视频分析或提炼需求时，严格按以下步骤推进：

### 1. 确认视频源与先决条件
- **视频来源**：
  - 本地视频：确认为绝对路径（如 `D:/videos/uefi_test.mp4`）；
  - YouTube：确认为公开可访问链接（`https://youtu.be/...` 或 `https://www.youtube.com/watch?v=...`）；
  - B 站视频：优先使用 `bilibili-content` 抓取 360p 轻量流（`qn=16`，体积仅 5~15MB）保存至本地 scratch 临时目录（如 `$LOCALAPPDATA/Temp/bili_temp.mp4`）。

### 2. 执行当前会话插件多模态分析（magpie Antigravity 插件 · 默认首选）
统一在当前会话直接走 magpie 当前 Antigravity 插件链路（不固定具体模型），严禁擅自唤起外部云端子脚本或 Google AI Studio API：
1. **原生视听一体分析（`video_analyze`）**：
   优先调用 `video_analyze(video_url="<本地视频绝对路径>", question="<结构化提炼提示词>")`。若桥接返回 `video_url is not supported`，立即切至 `ffmpeg` 抽 `2x2` 接触表（`fps=1/12,scale=960:-1,tile=2x2`）并用 `vision_analyze` 逐批读取（自带字幕与 PPT 时一轮即可完整提取）。
   结构化提炼提示词须涵盖：核心大纲、菜单层级路径、报错事件码/APIC ID、确切键值与操作红线。
2. **Whisper 按需辅助（仅限纯视觉降级或生僻词存疑时）**：
   若当前模型已原生完成音视频联合理解，**禁止无条件机械跑 Whisper**。仅在降级至 `vision_analyze` 抽帧或遇生僻专有名词存疑时，按需提取音频运行本地 Whisper（推荐 `small` 模型）交叉核对：
   ```bash
   ffmpeg -y -v error -i "<视频路径>" -vn -acodec pcm_s16le -ar 16000 "<音频.wav>"
   python -c "import whisper; model=whisper.load_model('small'); res=model.transcribe(r'<音频.wav>', language='zh'); print(res['text'])"
   ```
3. **即时清理**：
   分析完成后立即删除本地临时 `.mp4` 和 `.wav` 文件，保持环境零残留。

### 3. 备选外部脚本（仅在主模型不支持视频或用户显式指定时触发）
- 若用户明确要求走 cpa 端点或主模型报“已被过滤”：`python "<SKILL_DIR>/scripts/agentic-video-cpa.py" "<视频>" -o "<输出.md>"`
- 若用户明确要求 OpenRouter 渠道：`python "<SKILL_DIR>/scripts/distill_openrouter.py" "<视频>" -o "<输出.md>"`

---

## 批量场景的速率纪律（务必遵守）

- **避免高并发刷爆工具配额**：批量分析多条视频时建议串行或低并发推进，并在失败重试之间留出退避间隔，跳过已产出的结果文件（`[ -f "$OUT" ] && continue`）。
- **受限时及时换路**：同一视频连续 3 次 `video_analyze` 重试仍失败，改用 `vision_analyze` 抽帧拼图路线（见 `bilibili-content` 技能第 4 节），不要无限重试。
