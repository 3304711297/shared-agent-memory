Model routing: never hardcode a model name. Live model = session header (Model/Provider); persistent default = $HERMES_HOME/config.yaml 'model:' (default/provider/base_url). 'providers:' entries (magpie Antigravity plugin, workbuddy2api 127.0.0.1:8787, cpa 127.0.0.1:18080, openrouter) are candidates only — verify the endpoint is listening before treating one as active. auxiliary.* stays 'auto' — never change.
§
gh account: 3304711297. Edge Dev + chrome-devtools MCP (connect-only) + deepwiki MCP.
§
WorkBuddy2API (repo/workspace at D:\ai coding\GitRepos\workbuddy2api, Windows-only): Local reverse proxy on 127.0.0.1:8787/v1 supporting OpenAI Chat, Anthropic Messages, and OpenAI Responses. Tauri v2 shell + Safe Rust sidecar (crates/wb2a-*, workbuddy2api-core.exe); dynamic scheduler hot-reloads settings.json without restart.
§
Hardware: Mechrevo Aurora X (GM6AQ7C) i7-12800HX (8C8T) + 140W RTX 4070 Laptop 8GB VRAM + 24GB DDR5-6400 + 1TB NVMe. 8GB VRAM is scarce — keep background GPU consumers off. Models/runtime junctioned to D:. Local models at D:\HermesModels (MiniCPM5-2B, Qwen3.8-9B-Distill). Full ledger: topics/mechrevo-jiguangx-hardware-inventory.md; firmware: topics/mechrevo-jiguangx-bios-firmware-reference.md.
§
Memory single source of truth: Built-in MEMORY.md and USER.md inject in full each turn; Git shared lib 'shared-agent-memory' (memories/topics junction) holds long-form facts searched via search_files. Keep entries compact: subtract rather than raise cap.
§
PowerShell convention: Use 'pwsh -NoProfile' (Store alias, version-independent) + '[Console]::OutputEncoding=[System.Text.Encoding]::UTF8' for CJK.
§
Style: External-AI cross-review -> P0/P1/P2 spec; fixed scope, zero opportunistic refactoring. Local-First: full CI-equivalent + Release build locally before push; never block main session on CI. Config changes: present candidates + defaults + cost, await user confirmation. Global default: reasoning_effort=ultra.
§
Pitfall: Desktop freeze on model switch (#94486); SOP in topics/hermes-desktop-rewind-deadlock.md.
§
Shared memory invariant: D:\ai coding\GitRepos\shared-agent-memory MUST stay on 'main'. Checking out 'hermes' unlinks projects/ and breaks the memories/topics junction silently while git status remains clean. Self-check: 'python scripts/check_memory_layout.py' (identical scripts in truth and home).
§
In-house projects: Workspaces located in 'D:\ai coding\GitRepos\<name>' (e.g. tweakbyjie, workbuddy2api) — inspect local workspace before touching GitHub. workbuddy2api changes require TDD + mutation testing. Tauri update builds: avoid rigid byte baselines (use loose floor + index-*.js hash check in exe); use ThinLTO + 16 codegen-units + input-aware frontend skip for fast rebuilds. open-revo lives at D:\ai coding\open-revo (read-only build copy) and tracks upstream 'dev', never main.
§
ComfyUI Portable at D:\ai coding\ComfyUI (run_nvidia_gpu.bat, 127.0.0.1:8188). Qwen-Image-2.1 = local bf16 singles, 2.8s/it on 8GB via offload; workflow in comfyui skill.
§
Hermes update: SOP in skill hermes-update-troubleshooting; 'Desktop app build owed' -> `hermes desktop --build-only`. src deleted 2026-11-04, do not recreate.
§
Environment & Toolchain: Toolchain in D:\ai runtime (Node LTS, Py 3.14.8, PortableGit, uv, gh, pnpm via corepack; CARGO_HOME=D:\ai runtime\cargo with rsproxy sparse mirror). Corepack auto-switches pnpm to a repo's pinned `packageManager` (works); ERR_PNPM_BAD_PM_VERSION appears only if COREPACK_ENABLE_PROJECT_SPEC=0 disables that switch - never export it. pnpm's bash shim needed a `pwd -W` patch (MSYS mangles /d mounts into D:\d\...); `corepack enable pnpm` overwrites that patch. %USERPROFILE%\.local is active (gateway-locks & python3.12 shim); never delete. ELECTRON_RUN_AS_NODE=1 leaks in WorkBuddy terminal (Electron apps exit rc=0 silently; unset first). PowerShell has no Recycle Bin (quarantine to D:\ai runtime\_quarantine\). Windows Update auto driver install disabled (SearchOrderConfig=0).
§
JDKs: Eclipse Temurin 8/16/17/21/25 at D:\JAVA\temurin-*, Azul Zulu deleted. PCL CE only accepts 4-segment java.exe FileVersion; 5-segment builds (Zulu/Corretto) get dropped and deadlock startup during Loading.
§
Pitfall: never kill the proxy client (Karing/FlClash) while Windows system proxy points at it (ProxyEnable=1 -> 127.0.0.1:3067) — that severs Hermes' own upstream and freezes the session. Run karing://disconnect or set ProxyEnable=0 first, then stop/swap the client.
§
Hongguo desktop app (third-party): playback fails because upstream media API returns HTTP 200/0 bytes AND the V5 fallback cannot download its SDK assets (CDN 302 refused, allow_redirects=False). Copying the two shasum-verified assets into %APPDATA%\cn.guoban.desktop-companion\playback-sdk\74332 makes it play without restart. Details: topics/hongguo-desktop-playback.md; issue #1422.
§
workbuddy2api bundles: Python/CPython runtime retired (0c0c4f3); release builds run 'npm run build:sidecar' -> 'npm run build' -> 'npm run tauri build' (externalBin workbuddy2api-core.exe + resource turing_helper.cjs), verified via scripts/verify-build-artifact.mjs; single-job release.yml reuses green ci.yml on head_sha (pass target_commitish only on workflow_dispatch to avoid 403). Tauri >=2.13.1 fixes glib 0.18.5 Dependabot alert via gtk 0.19/glib 0.22.
§
GitHub raw/CDN proxy: direct raw.githubusercontent.com fails DNS and jsdelivr resets connections; pass `curl -x http://127.0.0.1:3067` or `HTTPS_PROXY=http://127.0.0.1:3067` for subprocesses.
§
youshouldknow repo (D:\ai coding\GitRepos\youshouldknow, MkDocs, main direct-push, no branch protection): its Bilibili watchdog tracks collection archives that return oldest-first, so paging on page.total is mandatory (a fixed page_size=30 silently skipped 12 videos in a 42-item collection); tracked set includes BVIDs found in any issue. link-check flaps on third-party 403/429/timeouts and skips deploy - throttle per host first, exclude+ledger second, never swap the global UA.
§
agy-cli (magpie-agy-bridge) runtime: injects <efficient_code_reading> (<=150 lines) and middle-truncates mcp_ide-tools_read_file outputs above ~9,824 bytes (full JSON spilled to .system_generated/steps/*/output.txt), whereas Hermes native limits are 2000 lines / 100K chars; limit=150-250 avoids truncation and parallel slices in one turn avoid serial round-trip overhead (details: topics/file-workflow-official-benchmark.md).