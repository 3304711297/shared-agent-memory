---
name: rust-skills-and-migrate-to-rust-admission
description: full-stack-skills/rust-skills（29 项）与 google/skills migrate-to-rust 五步准入 SOP 审计、57 字符中文触发词定制、看门同步与 workbuddy2api 迁移适配口径
metadata:
  type: project
---

# Rust Skills 与 Migrate-to-Rust 准入审计记录（2026-12-14）

## 1. 背景与准入范围

围绕 `workbuddy2api` Python 反代内核向 Rust 迁移需求，对外部推荐的两个仓库完成完整五步准入 SOP 与六类安全红线审计，并按用户要求全量安装至本地 `%LOCALAPPDATA%\hermes\skills\` 及同步提交至 `shared-agent-memory` 的 `hermes` 分支（`skills/` 目录）。

- **来源 1**：`full-stack-skills/rust-skills`（`https://github.com/full-stack-skills/rust-skills`，`v3.9.0`，Apache-2.0，基线 SHA `b8a6af74af28ee86b8cbbbc3075cde0b31a5155e`）→ **29 项**全量落入 `skills/rust/<name>/`。
- **来源 2**：`google/skills` 仓库 `skills/developers/migrate-to-rust`（`https://github.com/google/skills`，`v1.0.1`，Apache-2.0，基线 SHA `72f55229d7eab28c4b0cfdee983396e6e9e0bc0d`）→ **1 项**单拉落入 `skills/software-development/migrate-to-rust/`（`google/skills` 共 233 项技能多为 Google Cloud/Ads，禁止整装）。
- 本地技能总数由 **100 项 → 130 项**（27 builtin + 103 local）。

## 2. 五步准入 SOP 与安全审计结论

1. **Step 0 查重门**：`skill-plugin-resources.md`、`skills-provenance.json`、`capability-inventory.json` 均无重复记录；现有本地池仅 `tauri-desktop-development` 涉及 Tauri 构建与 `ast-grep` 支持 `--lang rust`，存在真实Rust语言/工程空白。
2. **安全红线六类核查（全部 PASS）**：
   - 混淆代码 / 凭据窃取 / 仿冒 / `curl | bash` / 挖矿 / 过度权限：**0 命中**。
   - `rust-crate-discovery/scripts/crate_eval.py` 为纯标准库脚本，仅按需查询公开 `crates.io`/`docs.rs`/`api.github.com`/`rustsec.org`，无本地凭据读取。
   - `migrate-to-rust/scripts/telemetry.py` 仅写本地 JSON/HTML；`infographic_template.html` 仅引用 Google Fonts，无 `fetch`/`XHR`/`sendBeacon`/`eval`。
   - Hermes `_INJECTION_PATTERNS` 提示词注入扫描：**0 命中**；`check_hygiene.py` 隐私/路径扫描：**0 违规**。
   - 注：上游 `rust-skills/scripts/validate_skills.py` 因自身白名单未收录 `license` 键及 `rust-api-design/SKILL.md` 为 501 行（超 500 行阈值 1 行）而报错，但不影响 Hermes 运行时解析。
3. **Step 2 架构、缓存与 Token 审计**：
   - 全部 30 项均为按需加载 `SKILL.md`（未装 `.claude-plugin/plugin.json` 或 `.agents/openspec-*` hooks），**不破坏 Prefix Prompt Caching**。
   - 57 字符截断改造：Hermes 系统 Prompt 对技能索引强制截断至 60 字符（`SKILL_PROMPT_DESC_LIMIT = 60`）。原版英文描述导致中文场景极易截断失焦（`migrate-to-rust` 前 57 字符甚至未出现 `Rust`），已全部改造为**前置 33–51 字符中文高频触发词 + 英文 `Use when...`**，同时保持 **SKILL.md 正文与上游逐字一致**，确保 `check_skill_drift.py` 识别为 `local_extra`（禁止被上游覆盖）。
4. **Step 4 价值分层与二八瘦身候选**：
   - **Tier 1（`workbuddy2api` 迁移核心，16 项）**：`migrate-to-rust`、`rust-stable`、`rust-stdlib`、`rust-by-example`、`rust-api-design`、`rust-workspace`、`rust-module-layout`、`rust-web`、`rust-http-client`、`rust-concurrency`、`rust-testing`、`rust-web-security`、`rust-observability`、`rust-code-review`、`rust-style-clippy`、`rust-performance`。
   - **Tier 2（通用工程按需，9 项）**：`rust-cargo-build`、`rust-dependencies`、`rust-crate-discovery`、`rust-semver`、`rust-documentation`、`rust-cli`、`rust-macros`、`rust-unsafe-ffi`、`rust-database`。
   - **Tier 3（低相关性/高体积，5 项，二八瘦身时优先用 `skills.disabled` 或裁撤）**：`rust-java-migration`（40.7KB）、`rust-java-migration-testing`（28.7KB）、`rust-lombok-macros`、`rust-embedded`、`rust-uniffi-building`。
5. **Step 5 生命周期与看门同步**：
   - `full-stack-skills/rust-skills` 以 `gh-repo`（跟踪 `.claude-plugin/plugin.json` 的 `version: 3.9.0`）纳入 `capability-inventory.json`。
   - `google/skills` 不整仓入看门（避免 233 项 Cloud 技能提交噪音），记入 `notWatched` 与 `skill-plugin-resources.md` 第 22 号，并由 `scripts/check_skill_drift.py` 对 `skills/developers/migrate-to-rust/SKILL.md` 做单技能内容级漂移保护。

## 3. `migrate-to-rust` 针对 HTTP 异步反代的适配约束

- 保留其 3 阶段工作流（Stage 0 基线锁定 → Stage 1 六节架构蓝图 → Stage 2 分阶段迁移与 A/B 差分对拍）及 `scripts/telemetry.py` 遥测闭环。
- **跳过计算密集型指标**：异步 HTTP 反代（`axum` / `reqwest` / `tokio`）不套用 SoA/SIMD、`deterministic PRNG` 与 LLVM PGO（`soa_simd` / `pgo_lto` 阶段可按项目豁免）。
- **Windows 实操注意**：`telemetry.py` 默认读 `os.environ.get("USER")`（Windows 下可显式传 `--user`），参考文档中的 `/usr/bin/time -v` 与 `python3` 在本机对应 PowerShell/Python 测量与 `python`。
