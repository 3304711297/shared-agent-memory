---
name: workbuddy2api-513-dual-channel-and-intl-11128
description: WorkBuddy 5.13.2/5.13.4 versioned layout, dual-channel Turing SDK, workbuddy.ai 11128 minimal 3-header contract, cache_retention/heartbeat live probes, and desktop import freshness invariant (2026-12-28)
metadata:
  type: project
---

# WorkBuddy 5.13.x Dual-Channel Turing SDK & Intl 11128 Probes (2026-12-28)

Verified against locally installed WorkBuddy CN `5.13.2` and WorkBuddy AI Intl `5.13.4`, landed in `3304711297/workbuddy2api` commits `1b18834`, `8bfd5cd`, and `764540c`.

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
  - `device_token_intl` defaults to `false` (hot-read from `settings.json`).
  - `turing_helper.cjs` keeps strict `index.cjs` requirement (no bare `.node` fallback; both `5.13.2` and `5.13.4` ship `index.cjs`).

## 2. Live Upstream Probes (2026-12-28)

- **CN `12153` revocation & OAuth `X-Device-Token`**:
  - A CN session created while `turing_helper.cjs` failed to locate `versions/5.13.2/` returned `401 / 12153 revoked` on refresh even after fixing SDK discovery.
  - Re-logging in after attaching `X-Device-Token` to `/v2/plugin/auth/state` and `/v2/plugin/auth/token` (never `/v2/plugin/account`) restored a fresh healthy session.
- **Intl `www.workbuddy.ai` `400 / 11128` minimal 3-header contract** (bisected on `deepseek-v4.1-flash`):
  - Required (dropping any one yields `400 / 11128`): `X-Conversation-Request-ID` (32-char hex) + `X-Conversation-Message-ID` (32-char hex) + (`X-Conversation-ID` or `X-Session-ID`, UUID).
  - Non-essential (omitting still returns `200 OK`): `cache_retention`, `X-Device-Token`, `X-Product`/`X-Agent-Intent`/`X-Private-Data`/`X-Auth-Method`/`X-Userinfo`/`Accept-Language`, `X-IDE-*`/`X-Client-*`/`X-Agent-Runtime`/`X-Agent-Core`/`X-Feature-Module`/`X-Requested-With`/`X-CodeBuddy-Request`, `X-Request-ID`, `baggage`, and UA bump (existing `5.5.2` UA passes).
- **CN `cache_retention` A/B (`deepseek-v4.1-flash`, 2s window)**:
  - Omitted, `"long"`, and `"short"` all automatically hit prompt cache (~2816/3050 tokens, ~91% credit drop). TTL retention beyond 5 minutes remains untested; keep `cache_retention` un-injected by default.
- **Session heartbeat endpoints** (`SessionPresenceService`):
  - `POST /v2/plugin/auth/sessions/heartbeat` works without prior `/sessions/report` on both realms, returning `200 {"next_heartbeat_seconds": 3554}` (CN) and `3584` (Intl) (~59 min interval, not 300s). Deferred until post-relogin `12153` recurs.
- **Intl OAuth flow (`www.workbuddy.ai`)**:
  - `POST /v2/plugin/auth/state?platform=workbuddy` -> `GET /v2/plugin/auth/token?state=...` (`code=11217` while pending) -> `GET /v2/plugin/account` (`code=0`).

## 3. Build & Desktop Import Invariants

- **Manual build**: `src-tauri/tauri.conf.json` `beforeBuildCommand` runs only `npm run build` and skips `build:sidecar`; always run `npm run build:sidecar` before `npm run tauri build -- --no-bundle` so GUI and sidecar share the same `version` / `build_sha` (otherwise `confirm_kernel_started()` aborts startup).
- **Desktop import freshness**: `%USERPROFILE%\.workbuddy\auth\workbuddy-desktop.info` can lag behind a newer OAuth login saved in `accounts.json`. `accounts_import_desktop` selects the freshest candidate per UID by `(lastRefreshTime, expiresAt)` and refuses to overwrite an existing healthy (no `invalidReason`) session with an equal-or-older file.

**Why:** Upstream 5.13.x silently broke legacy SDK discovery (`RC=1` -> `12153`), split CN/Intl SDKs into incompatible 3-arg vs 5-arg variants, and enforced 3 conversation headers on `www.workbuddy.ai` (`400/11128`).
**How to apply:** Keep CN/Intl SDK paths, variants, and caches strictly separated; keep `build:sidecar` ahead of manual `tauri build`; treat >5 min `cache_retention` TTL, `sessions/heartbeat`, bare `.node` fallback, and `extra_vars`/`harnessMetadata` as deferred until real failure samples appear.
