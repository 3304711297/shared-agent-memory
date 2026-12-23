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

基于本机 Magpie `agy-cli` 原生多模态视听链路（直调 `POST /v1/messages`）与按需 **Whisper** 辅助架构，实现对长视频、技术录屏、主板 UEFI/BIOS 操作教程以及公开网络视频的极限低 Token、零幻觉、高精度结构化蒸馏。

## 核心设计原则与架构演进（2026-10 升级）

1. **统一走当前会话插件原生视频处理指令，严禁盲目调用外部云端脚本**：
   - **痛点与反思**：早期设计的外部云端子脚本/后台代理路线（如 `agentic-video-cpa.py` / `distill_openrouter.py` 以及已废弃的 Google AI Studio 直连脚本 `distill.py`），不仅增加环境检查、跨进程传输与额外 Token 消耗，还引入鉴权与网络抖动故障点。
   - **最新铁律（2026-12-23 修订）**：**统一走本机 Magpie `agy-cli` 原生视听链路（不固定具体模型）**。`agy-cli` 插件（`0.1.155+`）已原生支持 Gemini 音视频/PDF；Hermes 的 `video_analyze` 在 `magpie-anthropic` 下报 `video_url is not supported` 属 **Hermes 协议转换漏网**（非插件不支持）。因此**零改动首选直接调本机 Magpie 网关 `POST /v1/messages`（Anthropic `type: "video"` base64）或 `/v1/chat/completions`（OpenAI `video_url`）**；B 站默认拉取 `720P`（`qn=64`），**若文件大小超过端点限制（如 `agy` 单请求 `24 MiB`，建议原始文件 `≤ 18 MiB`），必须逐档降低一档画质重新拉取（`720P qn=64` → `480P qn=32` → `360P qn=16`），直到大小合适为止**。**严禁未经用户明确允许自行使用 `vision_analyze`（如 `ffmpeg` 抽 `2x2` 接触表）替代原生 `video` 分析**——遇非 Gemini、降到最低画质仍超限或请求失败时，必须停下向用户说明原因并征求允许后再切换路线。**勿为绕开 `video_analyze` 把 Hermes 主会话强切到 `providers.magpie`（OpenAI）**——Magpie 同步会改回且曾触发原样透传 400。Google AI Studio API 已彻底停用并从本技能与规范中移除。
2. **原生视听一体优先，模型支持音频时禁提字幕与二次转录（2026-12-20）**：
   - **底层机理**：Magpie `agy-cli` 下的 Gemini 模型声明 `inputs: ["text", "image", "video", "audio", "pdf"]`，经 `view_file`/`read_file` 原生上传 MP4 时在注意力层同时处理画面帧与内嵌音频轨；
   - **跳过字幕提取与 Whisper**：**只要当前模型支持音频输入，就不要调用 B 站字幕接口提取字幕，也不要执行 `ffmpeg` 提取 WAV + Whisper 二次转录**。**仅在音频与字幕不对应时才提取字幕**（例如无声/纯 BGM 视频却有字幕介绍视频内容）；
   - **Whisper 的精准适用场景（仅降级/存疑时）**：
     - **纯视觉降级路（须用户明确允许）**：仅当用户明确允许替代原生 `video` 分析并回退到抽帧拼图/接触表（`vision_analyze`）纯画面路线时，才结合 Whisper 补齐听觉轨道；
     - **生僻术语存疑**：原片背景音乐嘈杂、发音模糊或涉及极其特殊的专有硬件缩写需要文字逐字确认时，按需用 Whisper 交叉核对。

---

## When to Use

- 用户发送或指定本地视频文件路径（`.mp4`, `.mkv` 等）、B 站视频（BV 号/链接）或公开 YouTube URL；
- 需要从视频中精准提取**屏幕画面证据**（如 UEFI/BIOS 菜单层级路径、拓扑结构图、代码 12 等设备管理器报错、性能跑分曲线）；
- 需要将长视频/技术演讲高保真转化为 Markdown 学习笔记或供 `cangjie-distill` 提取方法论；
- **执行原则**：绕开 Hermes `video_analyze` 协议转换漏洞，直调本机 Magpie `POST /v1/messages`（超限先逐档降画质 `720P→480P→360P`；>~90s 按 60–65s `VideoOptions` 时间窗分段请求），**严禁未经用户明确允许自行用 `vision_analyze` 替代原生 `video` 分析**；仅在用户允许纯视觉降级或生僻词存疑时按需辅助 Whisper。

---

## 路线选择（先看这张表，再动手）

**铁律：未明确强调云端时，坚决优先走「当前会话原生视听一体」路线。**

| 优先级 | 路线 | 适用条件 | 操作流程 / 命令 |
|---|---|---|---|
| **① 首选（默认）** | **本机 Magpie `agy-cli` 原生视听链路（直调网关）** | **默认必走**（当前 Gemini 模型，不固定具体模型） | 绕开 Hermes `video_analyze` bug，Python 直调 `POST <magpie>/v1/messages` 传 `type: "video"` base64（或 `/v1/chat/completions` 传 `video_url`）；超限先逐档降画质 `720P→480P→360P`，仍受阻须征求用户允许 |
| ② 辅助（须用户允许） | **纯视觉抽帧 + Whisper 辅助补齐** | **仅经用户明确允许**替代原生 `video` 分析时 | 1. 接触表抽帧 `vision_analyze`<br>2. `ffmpeg` 提取音频 $\to$ `whisper` 文本补充 |
| ③ 备选 | **cpa 端点工具集路线** | 仅在当前主模型不支持视频输入（报「内容已被过滤」）或用户明确指定 cpa 时 | `python scripts/agentic-video-cpa.py <视频>` |
| ④ 备选 | **OpenRouter 免费切片路线** | 用户显式指定 OpenRouter 渠道或配额告急时 | `python scripts/distill_openrouter.py <视频>` |

### `video_analyze` 的失效模式与根因（2026-12-20 本机实测修正）

**误判纠正**：`agy-cli` 插件自 `0.1.155`（`magpie-community/plugins#1612`，本机 `0.1.272` + Magpie `0.1.6879`）起**已原生支持 Gemini 的视频/音频/PDF 输入**（把内联 base64 写到 `<session>/attachments/<sha256>.<ext>`，临时开放 `view_file`/`read_file` 原生上传，画面+音频同步理解）。

`video_analyze` 在 `magpie-anthropic` 下报 `agy bridge: a content block of type "video_url" is not supported`（HTTP 400），**不是桥接不支持视频**，而是 **Hermes 侧的协议转换漏网**：
1. `tools/vision_tools.py:788-791` 硬编码 OpenAI `video_url` 块；
2. `agent/auxiliary_client.py:6221-6231` 的 `_is_anthropic_compat_endpoint` 只匹配 `minimax*` 或 URL 含 `/anthropic`，不匹配 `magpie-anthropic`（`http://127.0.0.1:3425`），导致已有的 `_convert_openai_images_to_anthropic`（第 6237 行支持 `video_url` → `video`）没运行；
3. `agent/anthropic_message_convert.py:187-203` 的 `_convert_content_part_to_anthropic` 对 `video_url` 走 `else: block = dict(part)` 原样透传给 `/v1/messages`。

**零改动立即可用方案（2026-12-20 已实测双路 HTTP 200，画面+音频同时识别）**：
直接向本地 Magpie 网关发请求（地址从 `%USERPROFILE%/.config/magpie/gateway.json`、密钥从 `%LOCALAPPDATA%/hermes/config.yaml` 读取，禁打印密钥，且用 `ProxyHandler({})` 直连回环）：
- **首选**：`POST http://<magpie_addr>/v1/messages` + `{"type": "video", "source": {"type": "base64", "media_type": "video/mp4", "data": "<b64>"}}`（Anthropic 格式，不依赖跨协议翻译）
- **等价备选**：`POST http://<magpie_addr>/v1/chat/completions` + `{"type": "video_url", "video_url": {"url": "data:video/mp4;base64,<b64>"}}`（Magpie 自动转为 `video` 块）

```python
import base64, json, os, re, urllib.request
gw = json.load(open(os.path.expandvars(r"%USERPROFILE%\.config\magpie\gateway.json"), encoding="utf-8"))
cfg = open(os.path.expandvars(r"%LOCALAPPDATA%\hermes\config.yaml"), encoding="utf-8").read()
m_model = re.search(r"^model:\s*\r?\n(?:\s+.*\r?\n)*?\s+default:\s*(\S+)", cfg, re.M)
m_blk = re.search(r"^  magpie-anthropic:\s*\r?\n((?:    .*\r?\n|\s*\r?\n)*)", cfg, re.M)
if not (m_model and m_blk): raise RuntimeError("model or magpie-anthropic block not found")
model_id = m_model.group(1).strip().strip("'\"")
m_key = re.search(r"^\s+api_key:\s*['\"]?([^'\"\r\n]+)", m_blk.group(1), re.M)
if not m_key: raise RuntimeError("magpie-anthropic api_key not found")
b64 = base64.b64encode(open(video_path, "rb").read()).decode("ascii")
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
# duration_ms <= 90_000 可单发；> 90_000 按 60–65s（5s 重叠）每窗发一次独立请求
windows = [(st, min(st + 65_000, duration_ms)) for st in range(0, duration_ms, 60_000)]
for st, et in windows:
    win_prompt = (
        f"请仅使用 read_file 的 VideoOptions(StartTime={st}, EndTime={et}, FPS=1, "
        f"ContentLayers=['frames','audio'], MediaResolution='medium') 读取 {st/1000:.0f}s–{et/1000:.0f}s。\n{prompt}"
    )
    body = {"model": model_id, "max_tokens": 2048, "messages": [{"role": "user", "content": [
        {"type": "video", "source": {"type": "base64", "media_type": "video/mp4", "data": b64}},
        {"type": "text", "text": win_prompt},
    ]}]}
    req = urllib.request.Request(f"http://{gw['addr']}/v1/messages", data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json", "x-api-key": m_key.group(1).strip(), "anthropic-version": "2023-06-01"})
    with opener.open(req, timeout=180) as r:
        resp = json.loads(r.read().decode("utf-8"))
        print(f"## {st//1000}s-{et//1000}s\n" + "".join(b.get("text", "") for b in resp.get("content", []) if b.get("type") == "text"))
```

**为什么不要把 Hermes 主会话强切到 `providers.magpie`（OpenAI）**：
- Magpie 的 `internal/agent/hermes.go` 会把 Anthropic 原生模型（`agy-cli/gemini-*`）固定拆在 `providers.magpie-anthropic` 下，每次同步都会改回；
- 且 `agy-cli` 因同时挂了 `@ai-sdk/openai-compatible` 生图模型，曾发生 3 次 `/v1/chat/completions` 未被翻译（`ep` 无 `→ /v1/messages`）而原样透传，触发 HTTP 400 `agy bridge: a tool without a valid name is not supported`（同 `yetone/magpie#7889`/`#7908` 类边界）。

> **长视频避坑（2026-12-20 / 2026-12-23 实测）**：直接把 >2 分钟的 720P MP4 扔给 `/v1/messages`（不指定时间窗）会触发 `INVALID_ARGUMENT (code 400): Unable to process input: the file or media data is empty, corrupted, or malformed.`——且实测对问题时段重编码（`libx264 main 3.1 yuv420p` + `aac 24kHz mono`）同样 400，排除下载损坏与 B 站封装问题；而**对原始未重编码的合适体积 MP4 按 60–65s 重叠窗口（5s 重叠）每窗发一次独立 `/v1/messages` 请求**，在提示词中显式指定 `read_file` 的 `VideoOptions(StartTime=..., EndTime=..., FPS=1, ContentLayers=['frames','audio'], MediaResolution='medium')`，实测 `#83`（4:32，5/5 窗）与 `#84`（5:14，6/6 窗）**全部一次 HTTP 200**，同时避免多窗累积进同一会话引发 `#2094` 卡顿/缓存归零。另外 `BV1hgU6zBE99`（竖屏 `720×1280` 4:40）实测 `qn=64` 达 `37.53 MiB`（超 `24 MiB` 上限），**以后遇超限必须先逐档降一档画质重新拉取（`720P qn=64` → `480P qn=32` → `360P qn=16`）直至大小合适**；遇 413、降到最低档仍超限或非 Gemini 拒绝时，**严禁未经用户明确允许自行回退 `ffmpeg` 抽 `2x2` 接触表走 `vision_analyze`**，必须停下向用户说明原因并征求允许；注意在 Hermes 修好上述协议转换前不要重试 `video_analyze` 工具本身。

**两层闸门，按顺序排查（2026-11-04 / 2026-12-23 实测）**：

1. **体积闸（上游，不是网关配置）**：cpa/OpenRouter 类上游曾报 `413 request body size (N bytes) exceeds limit of 16777216 bytes`（16 MiB 硬限制，原文件须 **≤ 12.5 MB**；`agy 1.6.1` 单请求内联媒体上限为 **24 MiB / 25,165,824 B**，原文件宜 **≤ 18 MB**）。改 Hermes/网关的 50MB 上限**不生效**。**B 站片源超限时先逐档降低一档画质重新拉取（`720P qn=64` → `480P qn=32` → `360P qn=16`）直到大小合适**；仅对本地片源或已降至最低档仍超限时再说明并压码（`ffmpeg -i in.mp4 -c:v libx264 -preset veryfast -crf 32 -maxrate 110k -bufsize 220k -c:a aac -b:a 32k -ar 22050 -ac 1 out.mp4`）。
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
  - B 站视频：优先使用 `bilibili-content` **默认请求 `720P`（`qn=64`，无登录态 HTML5 最高直出 `1280×720`；禁止默认降到 `360P`）**，如需 `1080P` 再由用户提供登录态/本地片源（禁止未经授权读取浏览器 Cookie 或执行 `bili login`）；保存至本地 scratch 临时目录（如 `%LOCALAPPDATA%\hermes\cache\scratch\<BVID>.mp4`）。**若文件大小超过端点体积限制（如 `agy` `24 MiB`，建议原始文件 `≤ 18 MiB`），必须逐档降低一档画质重新拉取（`720P qn=64` → `480P qn=32` → `360P qn=16`），直到大小合适为止并记录实际档位与体积。**

### 2. 执行本机 Magpie `agy-cli` 原生视听分析（默认首选）
统一走本机 Magpie `agy-cli` 插件链路（不固定具体 Gemini 模型），严禁擅自唤起外部云端子脚本或 Google AI Studio API：
1. **原生视听一体分析（直调 Magpie `/v1/messages`）**：
   因 Hermes 的 `video_analyze` 在 `magpie-anthropic` 下漏做 `video_url` → `video` 转换（必报 400），**直接按上文 Python 片段 `POST http://<magpie_addr>/v1/messages` 传 Anthropic `type: "video"` base64**（或 `/v1/chat/completions` 传 `video_url`）；短视频单发、>~90s 长视频按 `60–65s`（`5s` 重叠）每窗独立请求并显式指定 `VideoOptions(StartTime, EndTime, FPS=1, ContentLayers=['frames','audio'], MediaResolution='medium')`，同步提取画面+音频；**勿为绕开该 bug 把主会话强切到 `providers.magpie`（OpenAI）**。**禁止未经用户明确允许自行回退到 `ffmpeg` 抽 `2x2` 接触表走 `vision_analyze` 替代原生 `video` 分析**：遇超限先按 `720P→480P→360P` 逐档降画质重拉，若仍受阻、遇非 Gemini 或持续失败，必须停下向用户说明并征求允许。
   结构化提炼提示词须涵盖：核心大纲、菜单层级路径、报错事件码/APIC ID、确切键值与操作红线。
2. **支持音频输入时跳过字幕提取与 Whisper**：
   只要目标模型支持音频输入（如 `agy-cli` Gemini 均含 `audio`），**直接跳过字幕提取与 Whisper 转录**。**仅在音频与字幕不对应时才提取字幕**（如无声视频却有字幕介绍内容）；仅在降级至纯视觉 `vision_analyze` 抽帧或遇生僻专有名词存疑时，才按需提取音频运行本地 Whisper（推荐 `small` 模型）交叉核对：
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
- **受限时按规程降档或停下询问**：同一视频直调 Magpie `/v1/messages` 触发超体积时，先逐档降一档画质（`720P→480P→360P`）重新拉取直至合适；若仍失败或为非 Gemini 400，**禁止未经用户明确允许自行改用 `vision_analyze` 抽帧拼图替代原生 `video` 分析**，应停下说明阻塞并征求允许（不要重试已确认 400 的 `video_analyze` 或无限重试）。
