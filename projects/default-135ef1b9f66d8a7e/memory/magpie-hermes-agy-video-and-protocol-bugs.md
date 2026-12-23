---
name: magpie-hermes-agy-video-and-protocol-bugs
description: 2026-12-20 verified root causes and zero-config workaround for Hermes video_analyze 400 and Magpie OpenAI relay 400 on agy-cli
metadata:
  type: reference
---

# Magpie + Hermes + `agy-cli` Video & Protocol Bugs (2026-12-20)

Verified on local Magpie `0.1.6879` / `0.1.6882` (`127.0.0.1:3425`) + `@magpie-community/opencode-agy-cli-auth 0.1.272` + Hermes `main` (Windows 11).

## Attribution Summary

Neither failure is a bug in the `agy-cli` plugin itself:

| Symptom | Error | Root Cause Owner |
|---|---|---|
| `video_analyze` fails on both remote URL and local MP4 under `magpie-anthropic` | `HTTP 400: agy bridge: a content block of type "video_url" is not supported` | **Hermes** (missing `video_url` → `video` conversion on `magpie-anthropic`) |
| Switching Hermes main session to `providers.magpie` (`chat_completions`) fails on turn 1 | `HTTP 400: agy bridge: a tool without a valid name is not supported` | **Magpie routing** (3 calls logged `ep: "/v1/chat/completions"` with no `→ /v1/messages`, relaying Chat-shaped `tools[].function.name` untranslated to Anthropic-only `agy-cli`); plugin is only an indirect trigger |

## 1. Native Video Support & Hermes `video_analyze` Bug

- **Plugin fact**: Since `@magpie-community/opencode-agy-cli-auth 0.1.155` (`magpie-community/plugins#1612`), `agy-cli` **natively supports video, audio, and PDF** for `gemini-*` models. It writes inline base64 attachments to `<session>/attachments/<sha256>.<ext>` and temporarily enables `view_file`/`read_file` so Gemini sees frames and hears audio natively.
- **Earlier misdiagnosis corrected**: Previous 2026-12-02 notes assumed `magpie-agy-bridge` rejected video and forced `ffmpeg` `2x2` contact sheets. That was wrong for `0.1.155+`.
- **Exact Hermes defect chain** (related upstream `NousResearch/hermes-agent#72275`):
  1. `tools/vision_tools.py:788-791` hardcodes OpenAI `type: "video_url"`.
  2. `agent/auxiliary_client.py:6221-6237` `_is_anthropic_compat_endpoint` only matches `minimax*` or URLs containing `/anthropic`, skipping `magpie-anthropic` (`http://127.0.0.1:3425`), so `_convert_openai_images_to_anthropic` (which already maps `video_url` → `video`) never runs.
  3. `agent/anthropic_message_convert.py:187-203` `_convert_content_part_to_anthropic` falls through to `else: block = dict(part)` and forwards raw `video_url` to `/v1/messages`.
- **Zero-config verified workaround** (tested with 3s red→blue + 440Hz tone MP4; both returned HTTP 200 identifying colors and audio tone):
  - Preferred: `POST http://127.0.0.1:3425/v1/messages` (address from `%USERPROFILE%\.config\magpie\gateway.json`, key from `%LOCALAPPDATA%\hermes\config.yaml`, bypass system proxy via `ProxyHandler({})`) with Anthropic `{"type": "video", "source": {"type": "base64", "media_type": "video/mp4", "data": "<b64>"}}`.
  - Equivalent: `POST http://127.0.0.1:3425/v1/chat/completions` with OpenAI `{"type": "video_url", "video_url": {"url": "data:video/mp4;base64,<b64>"}}` (Magpie converts it to `video`).
  - **Step-down quality rule (2026-12-23)**: Re-fetch one quality tier lower at a time (`qn=64` 720P → `qn=32` 480P → `qn=16` 360P) until the file fits the endpoint limit (`agy 1.6.1`: `24 MiB`, keep raw `≤ 18 MiB`; e.g. vertical 720×1280 `BV1hgU6zBE99` at `qn=64` hit `37.53 MiB`). **Do NOT substitute `ffmpeg` `2x2` contact sheets + `vision_analyze` for native `video` analysis without explicit user permission** — if `qn=16`, non-Gemini, or endpoint failures block native video, stop and ask the user first.
  - Note: patching Hermes source locally is fragile because `hermes update` overwrites local edits.

- **Preferred default resolution & step-down rule (2026-12-20 / 2026-12-23)**: Default to **`720P` (`qn=64`)** on Bilibili via HTML5 (`platform=html5&high_quality=1&qn=64`) — the highest unsigned resolution (never silently default to `360P` `qn=16`; Wbi DASH unsigned caps lower at `480P`/`360P`). Only request `1080P` (`qn=80`) with a user-supplied logged-in session or local file — never read browser cookies or run `bili login` without explicit user consent. **When exceeding the endpoint's payload limit, re-fetch one quality tier lower at a time (`qn=64` 720P → `qn=32` 480P → `qn=16` 360P) until it fits**; do not substitute `vision_analyze` for native `video` analysis without explicit user permission.

- **Skip subtitle extraction when audio is supported (2026-12-20)**: Because `agy-cli` Gemini models declare `inputs: ["text", "image", "video", "audio", "pdf"]`, **do NOT probe/extract Bilibili subtitles or run Whisper** when sending video natively. **The only exception for extracting subtitles is when audio and subtitles do not correspond** (e.g. a silent video whose subtitles explain the video content). Only use Whisper on pure-vision frame-sheet fallback or obscure-term verification.

## 2. Why Not to Switch Hermes Main Session to `providers.magpie` (OpenAI)

- Magpie's `internal/agent/hermes.go` intentionally splits Hermes into `providers.magpie` (`chat_completions`) and `providers.magpie-anthropic` (`anthropic_messages`) and pins Anthropic-native models (`agy-cli/gemini-*`) under `magpie-anthropic` — re-syncing `config.yaml` back on sync (observed live via `applied.json`).
- Because `agy-cli` also lists `gemini-3.1-flash-image` with `npm: "@ai-sdk/openai-compatible"`, Magpie's provider-level protocol set includes both `chat` and `anthropic` (same seam as `yetone/magpie#7889` and `#7908`).
- In live logs (`usage.jsonl`), 3 Hermes calls on `chat_completions` (`13:47:25`, `13:47:42`, `13:50:38`) logged `ep: "/v1/chat/completions"` (no `→ /v1/messages`) and failed in 12–23ms with `agy bridge: a tool without a valid name is not supported` (`index.mjs:10494`, expects top-level `tool.name`). After `settings.json` / `applied.json` updated at `13:52:02`–`13:52:07`, the same cached session's next `/v1/chat/completions` call (same 19 tools, `xhigh`, `stream: true`) logged `ep: "/v1/chat/completions → /v1/messages"` with no 400, and synthetic probes with valid OpenAI tools (including `tool_search`, `strict`, `cache_control`, 19 tools, 90KB payload) all returned HTTP 200.
- **Unverified detail**: Magpie does not persist raw inbound request bodies or the exact `relay` branch evaluation, so the exact transient trigger that disabled translation for those 3 calls before `13:52:02` was not directly observed.

## 3. `agy 1.6.1` Long-MP4 `INVALID_ARGUMENT` & `VideoOptions` Windowing Workaround (2026-12-20)

- **Symptom**: Sending a clean 4.5-min 720P Bilibili MP4 (`6.36 MB`, `h264 High L51`, `aac 44.1 kHz`, `ffmpeg -v error -f null -` `rc=0`, `moov` before `mdat`) to `POST /v1/messages` without windowing instructions failed after `60.5s` with `INVALID_ARGUMENT (code 400): Unable to process input: the file or media data is empty, corrupted, or malformed.`
- **Controlled isolation**:
  - `15s` `-c copy` slice → HTTP 200 (`24.0s`) and `75s` `-c copy` slice → HTTP 200 (`11.6s`).
  - `180–275s` `-c copy` slice → HTTP 400 (`15.8s`), **and** cleanly re-encoded `180–275s` (`libx264 main L3.1 yuv420p` + `aac 24 kHz mono`) → still HTTP 400 (`21.3s`), ruling out Bilibili container quirks or file corruption.
  - Same full untouched 720P MP4 prompted with explicit `VideoOptions(StartTime=..., EndTime=..., FPS=0.5/1, ContentLayers=['frames','audio'], MediaResolution='medium')` for `0–60s`, `180–240s`, and `240–272s` → all HTTP 200 (`12–14s`).
- **Proven production pattern**: For videos longer than ~60–90s on `agy 1.6.1`, send **one fresh `/v1/messages` request per 60–65s window (5s overlap)** against the original untouched 720P MP4 with explicit `VideoOptions(StartTime, EndTime, FPS=1, ContentLayers=['frames','audio'], MediaResolution='medium')`. Verified end-to-end on two Bilibili episodes: 5/5 windows (272s) and 6/6 windows (314s), **11/11 HTTP 200** on the first attempt (`32–50s`/window), also avoiding multi-window context accumulation stalls (`google-antigravity/antigravity-cli#2094`).

[[agentic-video-distill-cpa-route]] [[youshouldknow-bilibili-watch-ci]] [[magpie-auto-group-hermes-model-picker]]
