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

## 5. Dual-Region Model Catalog Merge & Source Labels (`d3ee043`)

- **Why the console showed only `WorkBuddy`**: With an active Intl account, `models_fetch_all(None)` hit `workbuddy.ai/v2/enterprises/personal/models` (`404`, silently dropped by `combine_dual_endpoint_models`) + `codebuddy.ai/v3/config` (`200`, legacy tag `WorkBuddy`). Switching active to CN hit the mirror bug (`401` dropped, only `CodeBuddy`).
- **Additional live probe (2026-12-28)**: `https://www.workbuddy.cn/v3/config` returns `200` (41 items) but serves legacy/completion models (`codewise-completions`, `deepseek-r1-0528`, `deepseek-v3-0324`, `hunyuan-3b`) rather than the live CN catalog. Canonical catalogs remain `copilot.tencent.com/v2/enterprises/personal/models` (CN, 41) and `www.workbuddy.ai/v3/config` (Intl, 42; identical to `www.codebuddy.ai/v3/config`). Snapshot overlap: 15 shared / 26 CN-only / 27 Intl-only.
- **Unified dual-region fix (`d3ee043`, CI `#52298238479` green)**:
  - Desktop (`src-tauri/src/commands/billing.rs`): `models_url_for_auth` routes CN to `/v2/enterprises/personal/models` and Intl to `/v3/config` with zero cross-region `404`/`401` calls. `models_fetch_all(None)` fetches CN and Intl in parallel using each region's selected account (partial merge tolerated on single-region failure); source tags unified to `国内版` / `国际版` / `双端` (after dropping `disabled` entries; active region metadata preferred on overlap; availability scoped per owning region UID).
  - Frontend (`src/lib/domain/models.ts`, `src/views/ModelsView.svelte`): tag filter order `需授权 → 双端 → 国内版 → 国际版`; semantic badge styling (`国际版` `badge-accent`, `双端` `badge-ok`, `国内版` neutral `badge`) with tooltips.
  - Sidecar (`crates/wb2a-kernel/src/models.rs`): `ModelRegistry` probes CN and Intl candidate pools concurrently (keeping `endpoint_overrides` contract and per-region 5-account failover), includes account region (`:c`/`:i`) in cache keys, emits `/v1/models` `owned_by` as `workbuddy-cn` / `workbuddy-intl` / `workbuddy` (static fallback `codebuddy`), and scopes availability per region UID.
- **Wiring guard pitfall**: `tests/test_premarked_and_wiring.test.js` scans raw source text (including `#[cfg(test)]`) of `crates/wb2a-kernel/src/*.rs` for literal `https://copilot.tencent.com` and asserts exact count `2` for `super::shared::upstream_base_for(auth)` in `billing.rs`; always use `wb2a_types::accounts::UPSTREAM_BASE_CN` / `UPSTREAM_BASE_INTL` in assertions.
- **Observed test flake**: `wb2a-kernel` `checkin::tests::checkin_status_retries_once_on_401_and_claim_normalizes_10001` hit a one-off `503 != 200` on rerun and passed `53/53` immediately after (unrelated to model changes).

## 6. v0.6.1 Review Fixes, Dual-Region Credits & Live Intl E2E (`b4a952b`, `ff82a26`)

- **Review P2/P3 fixes & dual-region credits (`b4a952b`, CI `#52305426022` green)**:
  - **P2-1 OAuth persistence verification**: `TokenPollResult` adds `persisted` / `persist_error` / `account_uid`; `auth_poll` validates `/v2/plugin/account` (HTTP 2xx, `code == 0`, object `data`, non-empty `uid`) and re-reads after save; failures stash into bounded `PENDING_OAUTH_TOKENS` (cap 32) with `auth_retry_persist` and an `OAuthDrawer.svelte` retry button.
  - **P2-2 Strict UID isolation**: `get_headers_for_uid` delegates to `get_headers_for_uid_strict`; `select_account`, `record_failure_and_failover` (fetch headers before `switch_active_account`), and `recover_session_on_401` all fail closed on missing/deleted/decrypt-failed UID instead of falling back to `active_uid`.
  - **P2-3 Unified refresh validation**: shared `validate_refresh_response(status, body)` (HTTP 2xx, `code == 0`, object `data`, non-empty `accessToken`/`token`) covers both kernel background refresh and Tauri manual refresh; `merge_refreshed_auth` returns `Result` and refuses to clear `invalidReason` on empty/missing token; `accounts_refresh_token` re-reads after write; `is_definitive_refresh_dead` skips `status >= 500`.
  - **P3-1 Probe identity fail-closed**: `verify_probe_response_region` removes expected-UID fallback; missing `X-WorkBuddy-Active-Account`, unreadable account store, or unknown UID on 2xx returns unverified failure.
  - **P3-2 Decrypt-failure exclusion**: `AccountsCacheState` tracks `decrypt_errors` with sanitized logs (no plaintext token); `credential_readiness` returns `2` for lingering `$wbEncrypted` envelopes; `get_headers_for_uid_strict`, `force_refresh_headers_for_uid`, `refresh_all_expiring`, `heartbeat_all_active`, and `AccountRotator` exclude decrypt-failed accounts; all-failed yields `NoCredentials` instead of `RestrictionHold`.
  - **P3-3 Probe SSE completion**: requires non-empty text, no error event, and protocol completion marker (`[DONE]` / `message_stop` / `response.completed`), rejecting truncated natural EOF.
  - **Origin trust boundary**: loopback `chrome-extension://*` retained for compatibility with trust model documented in `middleware.rs` and `AGENTS.md` (configure `api_key` for stricter isolation).
  - **Dual-region model credits**: `ModelMetaItem` adds `credits_cn` / `credits_intl` / `tags_cn` / `tags_intl`; `ModelsView` via `describeRegionalMultipliers` splits into 国内/国际 rows when rate or promo tags differ (isolating per-region night promos) and merges single row with tooltip when equivalent.
  - **Verification**: `cargo clippy --workspace --all-targets --locked -- -D warnings` (0 warnings), `cargo test --workspace --locked` (334 passed), `check-premarked-sync`, `npm run build`, `npm run check` (0 errors / 0 warnings), `npm test` (156 node + 113 vitest passed).
- **Live Intl account E2E verification (2026-12-28)** (real `www.workbuddy.ai` account; real `/v2/plugin/auth/token/refresh` skipped to avoid rotating `refreshToken`):
  - Direct upstream: `GET /v2/plugin/account` `200` (`code=0`, UID match), `POST /v2/plugin/auth/sessions/heartbeat` `200` (`next_heartbeat_seconds: 3564`), `GET /v3/config` `200` (42 active), `GET copilot.tencent.com/v2/enterprises/personal/models` `200` (41 active), streaming `/v2/chat/completions` (`deepseek-v4.1-flash`, `x0.00`) `200` (`PONG`, TTFT 1187 ms, `saw_done=True`).
  - Confirmed live dual-region diffs: `deepseek-v4.1-flash` CN `'x0.11 credits'` vs Intl `'x0.00'`; `auto` CN missing vs Intl `'x0.15'`; `hy4.1-flash` CN `badge:限时免费` vs Intl `badge:new`; `hy4.1-flash-paid` CN none vs Intl `badge:new`.
  - Local gateway (`b4a952b`, `v0.6.1`): `/health` `200`, `/v1/models` `200` (71 models: `workbuddy:15`, `codebuddy:8`, `workbuddy-cn:26`, `workbuddy-intl:22`), all three SSE endpoints (`/v1/chat/completions` 966 ms, `/v1/messages` 960 ms, `/v1/responses` 903 ms) returned `200`, matching `X-WorkBuddy-Active-Account`, `completed=True`, `'PONG'`.
- **`AGENTS.md` cleanup (`ff82a26`, +54/-77)**: removed obsolete UI/Python/09-08 entries, synced module paths (`commands/proxy/`, `commands/update/`, `rotator/`, `auth/`, `vite.config.js`, `UpdateModal.svelte`), UA (`CLI/2.185.0` / `WorkBuddy/5.13.4`), `realm` writer (`ensure_auth_domain()`), P2/P3 invariants, and real Intl E2E record; `node --test tests/*.test.js` 156/156 passed (`paths-ignore: ['**.md']` skipped CI; Upstream Watch `#52476557245` green).
- **Closeout lesson**: Do not assume "no real Intl credentials" from stale docs without inspecting `%LOCALAPPDATA%\workbuddy2api\accounts.json` metadata first (see `evidence-before-absence-claims.md`).

**Why:** Upstream 5.13.x silently broke legacy SDK discovery (`RC=1` -> `12153`), split CN/Intl SDKs into incompatible 3-arg vs 5-arg variants, enforced 3 conversation headers on `www.workbuddy.ai` (`400/11128`), shipped `$wbEncrypted` auth files on non-`C:` installs whose decryption errors were masked behind plaintext legacy `.info`, and exposed asymmetric model-catalog endpoints where single-account dual requests collapsed region tags and hid the other region's catalog. The v0.6.1 review also surfaced false-success paths in OAuth/refresh, silent UID fallback, unverified region probes, silent decrypt-error scheduling, and truncated SSE EOF handling.
**How to apply:** Keep CN/Intl SDK paths, variants, caches, model-catalog/probe routes, and per-region credit/promo tags strictly separated; enforce `persisted === true` on OAuth, `get_headers_for_uid_strict` on UID routing, `validate_refresh_response` on refreshes, and protocol end markers on probes; keep `beforeBuildCommand` chained with `build:sidecar`; keep `cache_retention` and `extra_vars`/`harnessMetadata` un-injected; leave `device_token_intl` and `session_heartbeat` opt-in (default `false`); reference `UPSTREAM_BASE_CN`/`UPSTREAM_BASE_INTL` constants in kernel tests instead of literal URLs.
