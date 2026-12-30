---
name: workbuddy2api-deepseek-1214-system-padding
description: Live reproduction of DeepSeek-V4.1-Flash-1214 short-system "How can" collapse across workbuddy2api CN/Intl realms, ecosystem survey, and opt-in deepseek_pad_system toggle (12b5165, 2026-12-29)
metadata:
  type: project
---

# WorkBuddy2API DeepSeek-V4.1-Flash-1214 Short-System Collapse & Opt-In Padding (2026-12-29)

Follow-up to `karminski/deepseek-v4.1-flash-1214-issue-pov` (MIT), verified live against local `127.0.0.1:8787` (`workbuddy2api-core`) and shipped in `3304711297/workbuddy2api` commit `12b5165` (`12b5165f311ade5c8652e4f02292c6a90958f068`), CI Run `#52539198044` green (`Rust Check (Windows)` + `Frontend Check (Windows)`).

## 1. Live Reproduction Findings (Both Realms)

- **Endpoint limitations**: Upstream does not return `logprobs` and ignores `prefix: true` (treated as an ordinary assistant history turn), so reproduction uses natural generation.
- **Root cause scope**: Upstream checkpoint weights, not proxy request corruption.
  - CN (`www.codebuddy.cn`): no injected system prompt (`Hi` => `prompt_tokens=5` non-think / `31` think).
  - Intl (`www.workbuddy.ai`): `ensure_intl_system` only injects the ~12-token `INTL_FALLBACK_SYSTEM` (`Hi` => `prompt_tokens=19` non-think / `44` think), far below the ~270-token mitigation threshold.
  - Default thinking ON (`thinking: enabled`, `reasoning_effort: high` injected by `thinking.rs`) reduces frequency but does **not** eliminate collapse.
- **Natural-generation results (manually verified per sample)**:
  - `deepseek-v4.1-flash` Intl: non-think `T=0` `Hi` (`pt=19`) **5/5**; `"."` (`pt=7`) **5/5**; `"You are a helpful assistant."` (`pt=12`) **1/1**; default think ON `T=0` `Hi` (`pt=44`) **1/5** (automated regex missed `What can I\n I`, caught manually); think ON + `"."` (`pt=32`) **2/5**; non-think `T=1` 12 prompts (`pt=19–27`) **3/12**.
  - `deepseek-v4.1-flash` CN (routed via `X-WorkBuddy-Account`): non-think `T=0` `Hi` (`pt=5`) **4/5**; default think ON `T=0` `Hi` (`pt=31`) **3/5**; non-think `T=1` 12 prompts (`pt=5–13`) **4/12**.
  - `deepseek-v4.1-flash-sg` Intl: non-think `T=0` `Hi` (`pt=19`) **5/5**.
  - `deepseek-v4-flash` CN: non-think `T=0` `Hi` (`pt=5`) **5/5** (including `<wo>` angle-bracket branch); think ON (`pt=31`) **3/5**.
  - `deepseek-v4-pro` CN (control): non-think `T=0` `Hi` (`pt=5`) **0/5**.
  - With the ~270-token neutral behavioral prompt (`DEEPSEEK_SYSTEM_PAD`, `pt=275–283` / `300`): **0/27** across all tested cells (Intl non-think `0/5` `T=0` + `0/12` `T=1`, CN non-think `0/5` `T=0`, CN think `0/5` `T=0`).
- **Probe script gotcha**: `%LOCALAPPDATA%\workbuddy2api\accounts.json` stores `accounts` as a dict keyed by UID with nested `account` and `auth.domain` objects (not a list).

## 2. Ecosystem Survey (2026-12-29)

- No mainstream API proxy (`new-api`, `litellm`, `CLIProxyAPI`, `9router`, `sub2api`, `workbuddy2api-panel` forks) shipped a 1214 model/length-gated system-padding feature. The only targeted fix was inference-engine MoE masking (`sgl-project/sglang#58929` draft, unusable by API proxies).
- License-aware design reuse (repo is MIT):
  - `misakano7545/workbuddy2api-panel` (MIT, `internal/prompt/prompt.go::Append`): non-destructive insertion of a standalone `system` message right after the leading contiguous `system`/`developer` block.
  - `decolua/9router` (MIT, `open-sse/rtk/systemInject.js`): `\n\n`-segment idempotency and fail-open behavior across retries.
  - `karminski/deepseek-v4.1-flash-1214-issue-pov` (MIT): ~270-token neutral behavioral prompt.
  - `QuantumNous/new-api` and `yreidev/workbuddy2api-panel` are AGPL-3.0 (design reference only).

## 3. Implementation (`12b5165`, 9 files, `+393 / -1`)

- `crates/wb2a-protocol/src/chat.rs`: added `DEEPSEEK_SYSTEM_PAD`, `DEEPSEEK_MIN_SYSTEM_TOKENS = 270`, `needs_deepseek_system_padding` (scoped to `deepseek-v4.1-flash`, `deepseek-v4.1-flash-sg`, `deepseek-v4-flash`), and `ensure_deepseek_system_padding` (conservative `ascii/5 + non_ascii/2` token estimate so ~1,100-char English stays below threshold; preserves client messages and multimodal parts verbatim; segment-level idempotency; fail-open on missing/empty messages).
- `crates/wb2a-kernel/src/upstream_prep.rs`: hot-reads `settings.json.deepseek_pad_system` (default `false`) in `prepare_outbound_body` after `desensitize_body` / `apply_custom_model_settings` and before `ensure_intl_system_for_headers` (so Intl does not stack the 12-token fallback on top).
- Config & UI wiring: `crates/wb2a-types/src/config.rs`, `src-tauri/src/lib.rs`, `src/lib/api/types.ts`, `src/lib/stores/settings.svelte.ts`, `src/views/SettingsView.svelte` (`#chk-deepseek-pad-system` under Security tab, notes ~270 extra input tokens & slightly shorter replies), `tests/views/SettingsView.svelte.test.ts`, and `THIRD_PARTY_NOTICES.md`.
- **Verification**: `cargo clippy --workspace --all-targets --locked -- -D warnings` (0 warnings), `cargo test --workspace --locked` (347 passed, incl. 2 new tests), `node scripts/check-premarked-sync.mjs` OK, `npm run build && npm run check` (0 errors / 0 warnings), `npm test` (156 node + 114 vitest passed).
- **Pending user action**: manual `npm run tauri build -- --no-bundle` from repo root + restart to activate `12b5165` on `127.0.0.1:8787` (optional live toggle A/B retest afterward).

**Why:** Short-context / bare-chat callers on `workbuddy2api` hit high-frequency corruption on DeepSeek Flash models across both CN and Intl realms even with thinking enabled, while agent traffic with long system prompts and tools stays unaffected.
**How to apply:** Keep `deepseek_pad_system` opt-in (`false` by default) to avoid adding ~270 input tokens and altering reply length for clients that do not need it; keep the model allowlist limited to verified affected IDs (`deepseek-v4.1-flash`, `deepseek-v4.1-flash-sg`, `deepseek-v4-flash`); manually review raw outputs when testing greeting corruption because simple regexes can miss `\n` self-correction insertions.
