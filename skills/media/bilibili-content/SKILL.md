---
name: bilibili-content
description: "分析B站视频时必用。提取要点并总结。Use when analyzing Bilibili videos; extract and summarize."
version: 1.0.0
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [Bilibili, Video, Multimodal, Media, Summary]
    related_skills: [youtube-content]
---

# Bilibili Content & Video Analysis

Extract, summarize, and multimodally analyze Bilibili videos (BV IDs, short links, or video URLs).

## When to Use

Use when the user shares a Bilibili URL (`https://www.bilibili.com/video/BV...` or `b23.tv`), asks to summarize a Bilibili video, inspects chapters/slides, or asks technical questions about video content.

## Workflow

### 1. Extract BVID and Metadata

Parse the `BV...` identifier from the URL and fetch video details (title, description, duration, and `cid`):

```python
import urllib.request, json

bvid = "BV1RS3n6UEXS"
headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
meta_url = f"https://api.bilibili.com/x/web-interface/view?bvid={bvid}"
req = urllib.request.Request(meta_url, headers=headers)
with urllib.request.urlopen(req, timeout=10) as resp:
    data = json.loads(resp.read().decode("utf-8"))["data"]
cid = data["cid"]
title = data["title"]
desc = data["desc"]
```

### 2. Subtitle Probing Rule (Only When Audio ≠ Subtitles)

**Rule (2026-12-20)**: When the active model natively supports audio/video input (e.g. Magpie `agy-cli` `gemini-*`, whose catalog declares `inputs: ["text", "image", "video", "audio", "pdf"]`), **SKIP subtitle probing (`x/player/v2`) and Whisper**.

**The ONLY exception for extracting subtitles**: when **audio and subtitles do not correspond** (e.g. a silent/BGM-only video whose subtitle track actually explains the video content). Outside that case (or a pure-vision fallback with no audio support), do NOT probe or extract subtitles:

```python
sub_url = f"https://api.bilibili.com/x/player/v2?bvid={bvid}&cid={cid}"
req = urllib.request.Request(sub_url, headers=headers)
with urllib.request.urlopen(req, timeout=10) as resp:
    sdata = json.loads(resp.read().decode("utf-8"))
subtitles = sdata.get("data", {}).get("subtitle", {}).get("subtitles", [])
```

Only in those exception cases (audio ≠ subtitles, or pure-vision fallback without audio), if subtitles exist, fetch the JSON subtitle URL directly, format timestamps and dialogue, and analyze text directly without downloading video.

### 3. Multimodal Path: Stream Extraction & Direct Magpie `/v1/messages`

By default when the active model supports audio/video input (or when subtitles are disabled/missing on non-audio models), extract a 720P MP4 stream for multimodal model inspection:

1. **Fast HTML5 Stream (Zero-Signing, Default `qn=64` / 720P)**:
   Query the HTML5 endpoint requesting `qn=64` (720P, the highest unsigned stream) by default — **never default to `qn=16` (360P)**:
   ```python
   play_url = f"https://api.bilibili.com/x/player/playurl?bvid={bvid}&cid={cid}&qn=64&platform=html5&high_quality=1"
   req = urllib.request.Request(play_url, headers=headers)
   with urllib.request.urlopen(req, timeout=10) as resp:
       pdata = json.loads(resp.read().decode("utf-8"))
       if pdata.get("code") == 0:
           actual_qn = pdata["data"].get("quality")
           durl = pdata["data"]["durl"][0]["url"]
   ```
   `qn=64` yields `1280×720` (or `720×1280` vertical) MP4 directly without login cookies (typically ~6–15 MB for horizontal ~5-minute videos, though vertical/high-bitrate streams can reach ~37+ MiB as observed on `BV1hgU6zBE99`). Always check the actual byte size and record the actual `quality` returned. **If the file exceeds the endpoint/model limit (`agy 1.6.1`: `24 MiB`, keep raw `≤ 18 MiB`; `16 MiB` base64 endpoints: keep raw `≤ 12.5 MiB`), re-fetch one quality tier lower at a time (`qn=64` 720P → `qn=32` 480P → `qn=16` 360P) until it fits.** If the user explicitly asks for `1080P` (`qn=80`), ask for a logged-in source or local file — **do NOT silently read browser cookies or run `bili login` without explicit user consent**.

2. **Fallback Wbi Signing**:
   If the HTML5 endpoint returns non-zero, fall back to Wbi signing: fetch `img_url` and `sub_url` from `https://api.bilibili.com/x/web-interface/nav`, combine keys using the 32-char mixin table, and query `https://api.bilibili.com/x/player/wbi/playurl?bvid={bvid}&cid={cid}&qn=64&...`. (Note: unsigned Wbi DASH may cap video tracks lower than HTML5 — e.g. 480P vs HTML5 720P — verify returned track heights before downloading.)

3. **Stream Download with Referer**:
   ```python
   # Headers MUST include Referer to avoid 403 Forbidden from CDN
   dl_req = urllib.request.Request(durl, headers={
       "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
       "Referer": "https://www.bilibili.com"
   })
   # Save to scratch folder labeled with BVID, e.g. %LOCALAPPDATA%\hermes\cache\scratch\<BVID>_720p.mp4
   ```

4. **Multimodal Analysis & Native Audiovisual Understanding (本机 Magpie `agy-cli` 原生视听优先)**:
   - **零改动直调 Magpie 网关（2026-12-23 修订）**：`agy-cli` 插件（`0.1.155+`）已原生支持 Gemini 音视频；Hermes 的 `video_analyze` 在 `magpie-anthropic` 下报 `video_url is not supported` 属 **Hermes 协议转换漏网**（非插件不支持）。因此**勿直调 `video_analyze`，也勿为绕开该 bug 把主会话强切到 `providers.magpie`（OpenAI）**（Magpie 会改回且曾触发原样透传 400 `tool without a valid name`）。改按 `agentic-video-distill` 片段用 Python 直连 `POST http://<magpie_addr>/v1/messages` 传 Anthropic `type: "video"` base64（或 `/v1/chat/completions` 传 `video_url`），一轮完成画面+音频提取；**若文件超过端点体积限制，先逐档降一档画质重新拉取（`720P qn=64` → `480P qn=32` → `360P qn=16`）直至大小合适**；**对 >2 分钟视频，按 60–65s（5s 重叠）每窗独立发一次 `/v1/messages` 请求**，在提示词中显式要求 `read_file` 使用 `VideoOptions(StartTime=..., EndTime=..., FPS=1, ContentLayers=['frames','audio'], MediaResolution='medium')`，可避开 `agy 1.6.1` 在长片/未限定时间窗下报的 `INVALID_ARGUMENT (code 400)` 与多窗堆积卡顿（`#2094`）。**禁止未经用户明确允许自行使用 `vision_analyze`（如 `ffmpeg` 抽 `2x2` 接触表）替代原生 `video` 分析**；降到最低画质仍超限、非 Gemini 或分段持续失败时，停下说明原因并征求用户允许后再切换路线；
   - **Skip Subtitle Extraction & Whisper When Audio Is Supported (2026-12-20)**: When the model natively accepts video+audio input (e.g. Magpie `agy-cli` `gemini-*`), **skip BOTH Bilibili subtitle API probing and `ffmpeg` WAV + Whisper transcription**. **Only extract subtitles when audio and subtitles do not correspond** (e.g. silent/BGM-only video with explanatory subtitles); only run Whisper when falling back (with **explicit user permission**) to pure-vision frame sheets (`vision_analyze`, no audio stream) or verifying an ambiguous obscure term;
   - **备选云端降级**：仅在当前主模型不支持视频输入（报“视频内容已被过滤”）或用户明确指定云端时，才调用 `agentic-video-distill` 的 cpa / OpenRouter 脚本。

5. **Mandatory Immediate Cleanup**:
   Immediately delete temporary `.mp4` and `.wav` files from disk as soon as analysis completes to prevent disk bloat.

### 4. Subtitle-less video via frame sheets (`vision_analyze` fallback — requires explicit user permission)

**HARD RULE (2026-12-23): NEVER fall back to `vision_analyze` / contact sheets in place of native `video` analysis without explicit user permission.** First exhaust quality step-down (`qn=64` 720P → `qn=32` 480P → `qn=16` 360P). Only **after the user explicitly approves** replacing native `video` analysis (e.g. non-Gemini model, still oversized at `qn=16`, or persistent endpoint failure), build a **contact sheet** and read it with `vision_analyze`:

```bash
# 3 sheets of 12 frames each (4x3 tile) covering a ~9 min video
ffmpeg -y -v error -ss 5 -i in.mp4 -vf "fps=1/12,scale=768:-1,tile=4x3" -frames:v 3 sheet_%d.jpg
# zoom a single moment at full resolution when text is unreadable
ffmpeg -y -v error -ss 200 -i in.mp4 -frames:v 1 -vf "scale=960:-1" zoom.jpg
# stack several sheets/zooms into one image to cut vision round-trips
ffmpeg -y -v error -i a.jpg -i b.jpg -filter_complex "[0:v][1:v]hstack=inputs=2" out.jpg
```

Rules that save round-trips: sheets are downscaled for vision (a 3072px sheet becomes ~768px — on-screen text is unreadable), so **always follow a sheet read with `region`-cropped zooms** of the frames holding registry paths/commands. `hstack`/`vstack` need `inputs=N` (bare `hstack=top` errors). Naming a sheet after the wrong video is a real risk when processing many files — label temp paths with the BVID.

### 5. Downloading many bilibili videos

The `x/space/arc/search` and `x/space/navnum` endpoints need **wbi signing**; unsigned calls return the 412 HTML error page, not JSON. Two shortcuts that avoid implementing signing:

- **Video count**: `https://api.bilibili.com/x/space/navnum?mid=<UID>&jsonp=jsonp` — works unsigned, gives `data.video`.
- **Full upload list**: `https://api.bilibili.com/x/web-interface/search/type?search_type=video&keyword=<UP名>&order=pubdate&page=N` works unsigned (with `Referer: https://search.bilibili.com/` and a `buvid3` cookie); filter results by `mid == target_UID`. Search pages caps at ~3 pages / ~40 uploads, so cross-check the count against `navnum` and say so when the list may be partial.

For high-volume streams, sleep ≥2 s between `playurl` calls — the HTML5 endpoint starts returning the 412 page instead of JSON once throttled, and a failed `durl` extraction writes a 600-byte "mp4" that ffmpeg then rejects.

### 6. Fallback backend: `bili-cli` (uv tool, verified 2026-09-13 v0.6.2)

When direct `api.bilibili.com` calls hit the 412 throttle twice (stop-and-ask limit reached), switch to the local `bili` binary instead of tuning parameters:

```bash
bili search "关键词" --type video --max 5   # no login needed
bili video BV1BMtU6uEc6 --yaml              # no-login details (non-TTY defaults to YAML)
bili status --yaml                          # auth check; expect not_authenticated
```

Rules: `--subtitle` and feed/favorites require login — do NOT attempt; fall through to the multimodal chain (§3–4; probe §2 only when audio ≠ subtitles). NEVER run `bili login` (QR login touches login state — ask the user first). Same ≥2 s pacing for bulk queries.

## Pitfalls & Guidelines

- **Anti-Scraping 412**: Direct `urllib` or `curl` on the HTML video page will trigger HTTP 412 (Precondition Failed). Always use the JSON API endpoints (`api.bilibili.com/x/web-interface/view` and HTML5/Wbi playurl).
- **CDN 403 Forbidden**: Bilibili media CDNs (`upos-sz-*`) reject requests missing the `Referer: https://www.bilibili.com` header.
- **Default Quality 720P (`qn=64`), Step-Down Sizing & No Unapproved Vision Fallback (2026-12-23)**: Always request `qn=64` (720P — the highest unsigned Bilibili HTML5 stream) by default so BIOS menus, timings, and UI text stay legible — never silently default to `qn=16` (360P). For `1080P` (`qn=80`), ask for a logged-in/local source and never extract browser cookies or run `bili login` without explicit user consent. **When the downloaded file exceeds the upstream endpoint's hard payload limit (`~12.5 MB` raw for 16 MiB base64 endpoints; `agy 1.6.1` enforces `24 MiB / 25,165,824 B` per request, keep raw `≤ 18 MB`), re-fetch one quality tier lower at a time (`qn=64` 720P → `qn=32` 480P → `qn=16` 360P) until the size fits**, and report the actual quality and size used. **Never substitute `vision_analyze` / contact sheets for native `video` analysis without explicit user permission.**
- **Cross-Platform Scratch Path**: On Windows, never save temporary streams to bare `/tmp/...` paths. Native multimodal analyzers cannot resolve MSYS virtual paths. Always construct absolute native paths using `os.environ.get("LOCALAPPDATA") + "/Temp/..."` or `tempfile.gettempdir()`.
- **Zero-Remux Direct MP4**: Streams fetched from the HTML5 endpoint (`platform=html5&high_quality=1&qn=64`) are standard MP4 containers ready for consumption; do not run unnecessary `ffmpeg` remuxing passes unless the stream is corrupted.
- **Structured Multimodal Prompts**: For technical, tutorial, or news videos without subtitles, avoid vague prompts like "summarize the video". Explicitly ask for: 1. Core event/phenomenon; 2. Root technical cause or architecture; 3. Exact parameters, commands, or registry paths; 4. Limitations and actionable steps. This forces the model to extract high-density factual evidence.
- **Windows 系统代理与 10054 报错**: 在配置了全局本地代理（如 127.0.0.1:3067）的 Windows 环境下，Python urllib.request.urlopen 默认探测并走系统代理，请求 api.bilibili.com 易偶发 WinError 10054 连接重置。调用时应显式构建空代理处理器 `opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))` 直连 B 站 API。
