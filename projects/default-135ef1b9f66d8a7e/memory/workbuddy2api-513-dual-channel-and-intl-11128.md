---
name: workbuddy2api-513-dual-channel-and-intl-11128
description: WorkBuddy 5.13.2/5.13.4 versioned layout, dual-channel Turing SDK, workbuddy.ai 11128 minimal 3-header contract, cache_retention/heartbeat live probes, and desktop import freshness invariant (2026-12-28)
metadata:
  type: project
---

# WorkBuddy 5.13.x Dual-Channel Turing SDK & Intl 11128 Probes (2026-12-28)

Verified against locally installed WorkBuddy CN `5.13.2` and WorkBuddy AI Intl `5.13.4`, landed in `3304711297/workbuddy2api` commits `1b18834`, `8bfd5cd`, `764540c`, `50d21b8`, `6ccabf5`, `f21fd20`, and `8c3ee0b`.

## 1. Client 5.13.x Layout & Dual-Channel Turing SDK

- **Versioned layout**: Binaries and unpacked SDKs moved under `<install_root>/versions/<ver>/`. Discovery sorts version directories numerically descending and skips hidden dirs such as `.5.13.x.stub`.
- **Electron Node runtime**: Outer `WorkBuddy.exe` / `WorkBuddyAI.exe` (~545–655 KB) are Squirrel stub launchers. Always prefer `WorkBuddyAI-app.exe` / `WorkBuddy-app.exe` (~204 MB) under `versions/<ver>/`, and accept `WorkBuddy*.exe` only when sibling `resources/` exists.
- **New desktop auth paths** (in addition to legacy `%LOCALAPPDATA%\CodeBuddyExtension\Data\Public\auth\workbuddy-desktop.info`):
  - CN: `%USERPROFILE%\.workbuddy\auth\workbuddy-desktop.info`
  - Intl: `%USERPROFILE%\.workbuddy-ai\auth\workbuddy-desktop-ai.info` (encrypted `$wbEncrypted` envelope; `wb2a-atrest` now scans `versions/<ver>/` and `WorkBuddyAI-app.exe`)
- **Strict variant isolation** (`turing-sdk-variant.json`):
  - `domestic` (`5.13.2`): `channelId=109144`, 3-arg `configure(channelId, productName, productVersion)`.
  - `overseas` (`5.13.4`): `channelId=400111`, `tmfServerUrl="https://www.turingfraud.net"` (from `product.json` `.config.turingSdk`), 5-arg `configure(channelId, productName, productVersion, false, tmfServerUrl)`.
  - `findSdkDir` / `find_sdk_dir_for_variant_with` never fall back from `overseas` to `domestic`. `TuringTokenProvider` uses isolated domestic/overseas caches and singleflight locks.
  - `device_token_intl` defaults to `false` (hot-read from `settings.json`). Live-verified on `www.workbuddy.ai`: `overseas` SDK token (`1046–1050B`, isolated from `domestic` `1166B`) returns `200 OK` on streaming chat.
  - Bare `turing_sdk*.node` fallback (`f21fd20`): `turing_helper.cjs` (`findNativeNode`) and `wb2a-kernel::turing::looks_like_sdk` prefer `index.cjs` and fall back to bare `turing[_-]?sdk*.node` when absent. `strict=true` still requires `TuringShieldSDK.dll` or (`turing[_-]?sdk*.node` + Turing marker in `package.json`); arbitrary `.node` files remain rejected in both strict and loose modes. Live-verified loading `5.13.2` without `index.cjs` (`rc=0`, valid `v3:...` token).
- **Non-`C:` at-rest key discovery & import error surfacing (`6ccabf5`)**:
  - `wb2a-atrest::key_resolver` keeps `#![forbid(unsafe_code)]` (via `winreg 0.55` on Windows) and blind drive-root scanning disabled, while supporting explicit `WORKBUDDY_TURING_DRIVES` and exact `HKLM`/`HKCU` Uninstall registry roots (excluding `workbuddy2api` itself). Two-pass lookup prioritizes versioned `versions/<ver>/WorkBuddy*-app.exe` across all bases before root Squirrel stubs.
  - `accounts_import_desktop` collects all per-file `errors` instead of discarding `last_err` when another plaintext `.info` parses cleanly (prevents misleading "no newer desktop account" toast hiding `$wbEncrypted` decryption failures). `AccountsView` calls `loadAll()` in `finally`.

## 2. Live Upstream Probes (2026-12-28)

- **CN `12153` revocation & OAuth `X-Device-Token`**:
  - A CN session created while `turing_helper.cjs` failed to locate `versions/5.13.2/` returned `401 / 12153 revoked` on refresh even after fixing SDK discovery.
  - Re-logging in after attaching `X-Device-Token` to `/v2/plugin/auth/state` and `/v2/plugin/auth/token` (never `/v2/plugin/account`) restored a fresh healthy session.
- **Intl `www.workbuddy.ai` `400 / 11128` minimal 3-header contract** (bisected on `deepseek-v4.1-flash`):
  - Required (dropping any one yields `400 / 11128`): `X-Conversation-Request-ID` (32-char hex) + `X-Conversation-Message-ID` (32-char hex) + (`X-Conversation-ID` or `X-Session-ID`, UUID).
  - Non-essential (omitting still returns `200 OK`): `cache_retention`, `X-Device-Token`, `X-Product`/`X-Agent-Intent`/`X-Private-Data`/`X-Auth-Method`/`X-Userinfo`/`Accept-Language`, `X-IDE-*`/`X-Client-*`/`X-Agent-Runtime`/`X-Agent-Core`/`X-Feature-Module`/`X-Requested-With`/`X-CodeBuddy-Request`, `X-Request-ID`, `baggage`.
- **CN `cache_retention` A/B (`deepseek-v4.1-flash`, 2s and >5 min windows)**:
  - Both 2s (`~2816/3050` hit) and `322.6–322.8s` (>5m22s, `~4400` prompt tokens: `omit`, `"short"`, and `"long"` all hit `4224` tokens, `credit=0.01` vs `0.16` cold) match identically. Keep `cache_retention` un-injected by default.
- **Session heartbeat endpoints (`SessionPresenceService`, `f21fd20`)**:
  - `POST /v2/plugin/auth/sessions/heartbeat` works without prior `/sessions/report` on both realms (`200 {"next_heartbeat_seconds":3599}` CN, `3600` Intl). Shipped `5.13.2` `app.asar` clamps interval to `10..=3600s`, backoff `300s`, timeout `15s`. Implemented as opt-in hot-read `session_heartbeat` switch (default `false`) in `BackgroundTokenRefresher` + Settings UI; never sets `invalidReason`.
- **UA bump & `extra_vars`/`harnessMetadata` (`f21fd20`)**:
  - Shipped `@genie/agent-cli` is `2.185.0` and `genieVersion` is `5.13.2` / `5.13.4`. Default UAs bumped to `CLI/2.185.0 CodeBuddy/2.185.0` (CN) and `WorkBuddy/5.13.4 WorkBuddy AI/5.13.4 CLI/2.185.0` (Intl); both live-verified `HTTP 200`.
  - Scanning both `5.13.2` and `5.13.4` `app.asar` + `app.asar.unpacked` yielded `0` hits for `extra_vars` and `harnessMetadata`; keep un-injected (do not fabricate).
- **Direct Intl non-stream note**: `https://www.workbuddy.ai/v2/chat/completions` rejects `stream: false` with `400/11101` (`Non-stream chat request is currently not supported`); gateway auto-converts outbound requests to streaming.
- **Intl OAuth flow (`www.workbuddy.ai`)**:
  - `POST /v2/plugin/auth/state?platform=workbuddy` -> `GET /v2/plugin/auth/token?state=...` (`code=11217` while pending) -> `GET /v2/plugin/account` (`code=0`).

## 3. Build, Upstream Watch & Desktop Import Invariants

- **Automatic sidecar pre-build (`8c3ee0b`)**: `src-tauri/tauri.conf.json` `build.beforeBuildCommand` now runs `"npm run build:sidecar && npm run build"` (locked by `tests/test_bundle_runtime_workflow_contract.test.js`), so `npm run tauri build -- --no-bundle` keeps GUI and sidecar `version`/`build_sha` aligned automatically.
- **Upstream watch #71 closeout (`50d21b8`)**: Adopted `misakano` `06bb658c` TPS burst guard (`tps_duration_ms()`) and `maiphucgiang` `33cf6e5e` non-string non-null `reasoning` passthrough (`11101`); Issue #71 auto-closed by `Upstream Watch`.
- **Desktop import freshness**: `%USERPROFILE%\.workbuddy\auth\workbuddy-desktop.info` can lag behind a newer OAuth login saved in `accounts.json`. `accounts_import_desktop` selects the freshest candidate per UID by `(lastRefreshTime, expiresAt)` and refuses to overwrite an existing healthy (no `invalidReason`) session with an equal-or-older file.

## 4. Model Endpoint Asymmetry & `v0.6.1` Region-Isolated Probe (`acc655e`, `8c29d4b`)

- **Live model-catalog endpoint asymmetry (2026-12-28)**:
  - CN account: `https://copilot.tencent.com/v2/enterprises/personal/models` returns `200` (41 models); `https://www.codebuddy.ai/v3/config` returns `401`.
  - Intl account: `https://www.workbuddy.ai/v3/config` and `https://www.codebuddy.ai/v3/config` return `200` (42 models); `https://www.workbuddy.ai/v2/enterprises/personal/models` returns `404`.
- **Region-isolated connectivity probe & manual model picker (`v0.6.1`)**:
  - `shared.rs` adds `AccountRegion`, `account_region_of`, `account_display_label`, and `select_account_for_region` (skips `disabled`, `invalidReason`, and un-decrypted `$wbEncrypted`; prefers unexpired then active UID).
  - `models_fetch_all(region)` keeps `None` behavior unchanged for `ModelsView`; explicit `cn`/`intl` queries only the matching region's working endpoint and reads `model_availability` for the target UID.
  - `proxy_test_chat(port, model, protocol, region)` rejects empty model (no `glm-5.3-flash` fallback), sends `X-WorkBuddy-Account`, and fails closed if response header `X-WorkBuddy-Active-Account` belongs to the opposite region (prevents false green on Fail-Open fallback).
  - `OverviewView` defaults probe model to unselected (`""`) with a collapsed manual-expand dropdown (lazy per-region fetch, search, Escape/outside-click close, clear button) and `cn`/`intl` switcher (resets model on switch; disables probe when region lacks usable accounts; styles `.seg-tab[aria-pressed="true"]`).
  - `README.md` synced (5.13.x dual-channel, env vars, `device_token_intl`/`session_heartbeat`, `beforeBuildCommand`, Axum/Tokio); `docs/FRONTEND-SPEC.md` marked archived.
  - Released as `v0.6.1` (CI `#52288033354` green; Release `#52288631602` green with 6 duplicate checks skipped).

**Why:** Upstream 5.13.x silently broke legacy SDK discovery (`RC=1` -> `12153`), split CN/Intl SDKs into incompatible 3-arg vs 5-arg variants, enforced 3 conversation headers on `www.workbuddy.ai` (`400/11128`), shipped `$wbEncrypted` auth files on non-`C:` installs whose decryption errors were masked behind plaintext legacy `.info`, and exposed asymmetric model-catalog endpoints where unpinned probes could silently hit the wrong region.
**How to apply:** Keep CN/Intl SDK paths, variants, caches, and model-catalog/probe routes strictly separated; keep `beforeBuildCommand` chained with `build:sidecar`; keep `cache_retention` and `extra_vars`/`harnessMetadata` un-injected; leave `device_token_intl` and `session_heartbeat` opt-in (default `false`).
