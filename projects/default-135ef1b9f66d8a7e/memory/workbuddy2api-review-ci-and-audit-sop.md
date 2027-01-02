---
name: workbuddy2api-review-ci-and-audit-sop
description: WorkBuddy2API 全量四门禁验证、BrowserSkill (bsk) 免附件 GitHub 驱动 ChatGPT 复审收口 SOP，以及 Windows 1-ULP 浮点抖动 / 15.6ms 调度抖动冻结单调时钟 / Half-Open 探针释放 / contextlib.nullcontext / Rust 原子写清理校验坑位沉淀
metadata:
  type: project
---

# WorkBuddy2API 工程验证、CI 稳定化与免附件双模型复审 SOP（2026-12-08；2026-12-15 Rust 边车切换更新）

## 一、WorkBuddy2API 本地全量验证与工作树规范

### 1. 必跑门禁清单（代码改动后全跑）
自 `0c0c4f3` 起 Python 运行时与 Linux CI 已彻底退役，内核由 Safe Rust 边车 `crates/wb2a-*`（`workbuddy2api-core.exe`）+ `turing_helper.cjs` 承担；切勿再找 `.venv` / `pytest` / `.py` 脚本。改动后在仓库根运行：
1. `cargo clippy --workspace --all-targets --locked -- -D warnings`（Rust 全工作区零警告门禁）
2. `cargo test --workspace --locked`（覆盖 `types/atrest/protocol/kernel/sidecar/src-tauri` 与 CLI/HTTP 黑盒集成测试）
3. `node scripts/build-sidecar.mjs --dev`（预置 `workbuddy2api-core-<triple>` 供 Tauri `externalBin` 使用）
4. `node scripts/check-premarked-sync.mjs`（锁定 `GPT_FALLBACK_MAP` 与 `GPT_PREMARKED` 键集一致）
5. `npm run build && npm run check`（`vite build` + `svelte-check`）
6. `npm test`（`node --test tests/*.test.js && vitest run`）

### 2. 操作禁忌
- **绝不执行桌面打包**：禁止 `npm run tauri build` / `cargo tauri build`（由仓库主按需手动构建；自 `8c3ee0b` 起 `tauri.conf.json` 的 `beforeBuildCommand` 已改为 `npm run build:sidecar && npm run build`，直接运行 `Push-Location "<repo>"; try { npm run tauri build -- --no-bundle } finally { Pop-Location }` 即可保证主程序与边车版本/`build_sha` 一致）。
- **绝不干扰运行中反代**：禁止 kill 运行中的 proxy 进程或占用 `8787` 端口。
- **WIP 隔离暂存**：提交前先检查工作区是否有用户未提交 WIP；仅对目标文件执行 `git add -- <paths>`，禁止 `git add -A` / `git commit -a` 混入或回滚他人改动。
- **前端重构成型状态**：Svelte 5 + TypeScript + Vitest 重构及 `HideToTray` WebView 销毁重建已合流 `main`，对应设计与实施计划已归档至 `docs/superpowers/specs/2026-12-06-frontend-redesign-design.md` 与 `docs/superpowers/plans/2026-12-06-frontend-redesign-plan.md`（提交 `3cd8087`）。

---

## 二、BrowserSkill (`bsk`) × ChatGPT 免附件 GitHub 复审 SOP

当 ChatGPT 线程已具备 GitHub 工具集成、或免费档附件配额紧张时，采用「纯文本 SHA + CI Run URL」替代本地上传大包：

1. **浏览器实例与会话生命周期**
   - 启动前先跑 `bsk.exe browsers --json` 取实际在线浏览器 `instance_id`（显式传 `--browser <id>`）；若共享 daemon 已在线则附加 `BSK_AUTO_START=0`。
   - `browsers` 为空表示用户浏览器未打开，先核查状态或由用户打开，不擅自另起无关浏览器或重启共享 daemon。
   - 会话结束（含异常 `finally`）必须执行 `bsk.exe session stop <sid> --json`，结束后核对 `bsk.exe status --json` 中 `sessions: []`。
2. **导航与 DOM 读写稳态**
   - `session start` 后初始停在 `about:blank`，直接调 `cooperate sync` 易失败；先执行 `bsk.exe navigate <thread_url> --session <sid> --wait-until domcontentloaded --json` 并等待约 5s，再借助 `%LOCALAPPDATA%\hermes\skills\web\bsk-compact-page-read\scripts\table.py` 的 `table.evaluate` 读写。
   - **纯文本提交格式**：提供 `owner/repo`、完整 **40 位 Commit SHA**（`git rev-parse HEAD`）、GitHub Actions Run ID/URL 与明确收口判定标准（`P0/P1/P2` 及要求 `CLOSED` 条件）。
3. **Thinking 长流断线恢复与文本抽取**
   - Thinking 过程中页面可能同时显示「跳过」按钮与 `停止` 按钮；**仅当正文末尾出现 `连接已中断`（如连续 ≥ 2 个轮询周期）且存在「跳过」按钮时才点击「跳过」恢复**，避免在正常 Thinking 期间误点跳过。
   - 轮询退出条件：`not hasStop and not hasSkip` 且正文长度连续稳定，避免截断在半途回复。
   - 抽取最终回复优先读取 `main article` 末条（兼容 `[data-message-author-role="assistant"]` 选择器在部分加载/改版场景返回 0 条的问题）。

---

## 三、本轮审校与 CI 收口高频缺陷沉淀

1. **Windows `time.monotonic()` 同 tick 1-ULP 浮点上溢（`41564b2`）**
   - `until = t0 + sec; remain = until - time.monotonic()` 在 Windows 下若两次 `time.monotonic()` 落在同一时钟 tick，IEEE-754 加减舍入可能产生约 `+1 ULP`（CI Run `48013370179` 实测 `remain = 1800.0000000000002`），触发 `assert remain <= sec` 偶发红灯。
   - 修复口径：对剩余时间上界断言加 `1ms` 容差（`<= sec + 0.001`），同时保留常量精确值与下界校验，避免篡改业务冷却时长。
2. **Half-Open 单飞探针 `_release_probe` 全路径防泄漏（`fbd4bbb`）**
   - **非流式**：不能只在 `except` 与 `for attempt` 循环后释放探针——循环内命中 `11140` 拦截返回 `400` 或确定性错误提前 `return JSONResponse(...)` 会跳过循环后清理导致 `_PROBE_INFLIGHT` 永久泄漏；应统一用 `try ... finally` 包住整段重试循环（同时兜底未预期 `Exception`）。
   - **流式封装**：若包装协程先 `await pacer_ctx.__aenter__()` 再进入 `async for chunk in _stream_upstream(...)`，在进入异步生成器前失败不会激活生成器内的 `finally`。应设 `stream_entered = False`（进入 `async for` 前置 `True`），并在封装 `finally` **任何 `await` 之前**仅当 `not stream_entered` 时补调 `_release_probe`，防止 `await` 期间误清并发新请求刚持有的探针。
3. **`contextlib.nullcontext` 误写成 `asyncio.nullcontext`（`fbd4bbb`）**
   - `asyncio` 模块无 `nullcontext`，当 `_get_pacer()` 返回 `None` 时 `asyncio.nullcontext()` 会直接抛 `AttributeError`。应从 `contextlib` 导入 `nullcontext`（Python 3.10+ 原生支持 `async with`）。
4. **Rust 原子写临时文件隔离后的单测同步与账号读写锁（`253e9d0`）**
   - `atomic_write_file` 将临时文件名改为 `{file_name}.{pid}.{seq}.tmp` 防并发碰撞后，原有 `!dir.join("accounts.json.tmp").exists()` 断言会假绿（新格式残留 `.tmp` 测不到），须改为扫描目录不存在任何 `.tmp` 后缀文件。
   - `accounts.json` 跨命令并发写通过 `lock_accounts()` 保护，且异步刷新（`accounts_refresh_token`）只可在读凭据与 `await` 后重读合并写回时持短锁，严禁跨越 `.await` 持标准库 `std::sync::Mutex`。
5. **Windows CI `15.6ms` 调度抖动触发单调时钟序列偶发失败（`98debf8`）**
   - 与「同 tick `1-ULP` 上溢」不同，即使在同步连调 `pacer._reserve_delay(None)` 的列表推导式里（`tests/test_request_pacer.py::test_global_min_interval`），Windows VM `15.6ms` 时钟粒度的调度切换仍可使相邻两次真实 `time.monotonic()` 前进约 `16ms`，导致 `delay[1] = 0.034` 击穿 `rel_tol=1e-3`（在 `v0.4.0` Windows CI 实测复现）。
   - 修复口径：用 `monkeypatch.setattr("request_pacer.time.monotonic", lambda: clock[0])` 显式冻结时钟验证「零间隔排队（`0 / interval / 2*interval`）」，再手动推进 `clock[0] += 0.016` 验证「流逝补偿与刻度递进」，彻底消除环境时钟抖动。

**Why:** 本轮修复覆盖了「双端 CI 稳定化、Half-Open 探针生命周期防泄漏、Rust/Python 账号状态原子写锁、以及无附件 ChatGPT Thinking 自动化复审」的完整闭环，上述五类边界漏洞在 Windows 单调时钟或特定错误分支下极易隐匿或复发。
**How to apply:** 后续对 `workbuddy2api` 做代码改动或审校收口时，先跑全第一节当前 6 项 Rust/Node/前端门禁（禁触 `8787` 与 `npm run tauri build`）；下文第三节第 1/2/3/5 条所涉 `converter`/`request_pacer` 已随 Rust 边车迁移归档，仅作边界语义参考。

---

## 四、2026-12-15 Safe Rust 边车迁移收口与依赖/缓存避坑

1. **Python 彻底退役与异常 `finish_reason` 拦截（`0c0c4f3`、`20c6242`、`c7561bd`）**：
   - `converter.py`、`src-tauri/runtime` 与 Linux CI 已彻底移除，代理内核统一为 `crates/wb2a-*`（`#![forbid(unsafe_code)]`）；打包走 `npm run build:sidecar` + `npm run build` + `cargo tauri build`，由 `scripts/verify-build-artifact.mjs` 校验主 exe 与边车载荷。
   - 借鉴上游 `423c771c` / `564ccfbc`：`wb2a-kernel` 与 `wb2a-protocol` 统一拦截 `error` / `abort` / `aborted` / `network_error` 等异常 `finish_reason` 并最多排空 4 帧捕获尾部 `usage`，同时剥离与提示词正文粘连在同一行的 `x-anthropic-billing-header` 元数据前缀。
2. **Tauri `glib 0.18.5` Dependabot 告警根治（`b7c1ff7`）**：
   - `GHSA-wrw7-89jp-8q8g`（`RUSTSEC-2024-0429`）源自 `tauri 2.x` 旧小版本间接依赖的 `gtk 0.18` / `glib 0.18.5`；不要用 `audit.toml` 忽略，将 `tauri` 升至 `2.13.1`（带动 `gtk 0.19` / `glib 0.22.11`）及 `@tauri-apps/cli` 升至 `^2.13.1` 即可无害根治。
3. **GitHub 网页侧边栏语言占比缓存滞后判定**：
   - 仓库大幅更换语言后，GitHub 网页 `/_sidebar` 语言条会短时继续返回更早 commit 的缓存快照；核实当前真实语言统计应查 REST `/repos/{owner}/{repo}/languages` 或 GraphQL `languages` 字段，不可仅凭侧边栏缓存误判推送失败。

---

## 五、2026-12-16 `v0.5.0` 收口：纯 Windows 化、Fail-Closed 锁与 CI/Release 去重

1. **架构边界拍板：仅支持 Windows 端（`d73cc31`、`4b2beea`）**：
   - 用户于 2026-12-16 明确拍板：`workbuddy2api` **仅支持 Windows**，后续不会支持 Linux / macOS / WSL / Android；禁止再引入跨平台/WSL 分支或非 Windows CI job。
   - 已删除 `ci-linux`（`70f34fa`）、`wb2a-sidecar` `--wsl`/`--scan-all-users`/XDG/`SIGTERM`、Unix `0o600`、`proxy.rs` Unix 进程树/非 Windows target、`wb2a-atrest` Linux/macOS 路径探测及 `tauri.conf.json` `icon.icns`/`android` 配置；`upstream-watch.yml` 亦统一至 `windows-latest`（仅保留 Windows API 所需的极简编译桩及 Git Bash 命令提示）。
2. **17 项审计加固与 `accounts.json` Fail-Closed 文件锁（`038003b`、`70f34fa`）**：
   - `src-tauri/src/commands/shared.rs::lock_accounts` 与 `wb2a-kernel` `CredentialManager::lock_accounts_file` 已移除 `.ok()` 静默降级：跨进程加锁失败必须 **fail-closed** 返回错误，严禁无锁读写 `accounts.json`。
   - `target_uid` 缺失或未匹配时禁止回退 `active_uid`，刷新非活跃账号时禁止覆写旧版 `workbuddy-desktop.info`，Tauri 手动刷新请求头与内核对齐；`11140` 连坐按 realm 冷却（`restriction_pause_remaining(realm)`）接入 `rotator`/`middleware`；`Authorization` 解析防非 UTF-8 panic，`/api/desensitize_check` 加请求体大小上限。
3. **CI 与 Release 去重 + `action-gh-release` HTTP 403 陷阱（`b92cefe`、`1fe5699`）**：
   - 移除 `ci.yml` 的 `workflow_call:`，`release.yml` 合并为**单 Job（`release`）**，声明 `permissions: contents: write, actions: read`：将 `tag` 与 `tauri.conf.json` 版本校验（`id: ver`）前置至 `npm ci`/Rust 安装前快退；随后查询 `ci.yml` 同 `head_sha` 运行结果（`id: ci`），已通过则跳过 6 项重复检查（`check-premarked-sync`、`build`、`check`、`test`、`clippy`、`cargo test`），未通过则复用 `--release` 边车同机补跑，若最近已完成的 `ci.yml` 非 `success` 则 fail-closed 阻断。
   - **Tag 发布 `target_commitish` 403 坑（`1fe5699`）**：`push: tags: v*` 触发发版时，若向 `softprops/action-gh-release` 显式传 `target_commitish: ${{ github.sha }}` 且对应提交范围修改过 `.github/workflows/`，GitHub API 会因 `GITHUB_TOKEN` 缺少 `workflows: write` 返回 `403 Resource not accessible by integration`。规范：仅 `workflow_dispatch` 传入 `target_commitish`（`${{ github.event_name == 'workflow_dispatch' && github.sha || '' }}`），tag 推送留空。
   - **`windows-latest` Bash CRLF 防御（`3675381`）**：Bash `$(...)` 仅剥 `\n` 不剥 `\r`，`upstream-watch.yml` 全部 `get_issue()` 在 `printf` 前先执行 `out=${out//$'\r'/}`（并由 `tests/test_upstream_watch_contract.test.js` 锁定），防止 `gh --jq` 输出 `\r\n` 污染参数。
   - **`v0.5.0` 发布验证**：`715ded9` 推进版本后于 `1fe5699` 打标发布，[CI Run #49748594442](https://github.com/3304711297/workbuddy2api/actions/runs/49748594442) 与 [Release Run #49749787442](https://github.com/3304711297/workbuddy2api/actions/runs/49749787442)（6 项重复检查 `skipped`）均绿，NSIS 安装包已正式上线。
4. **测试与 Tauri 增量打包约束**（自根 `MEMORY.md` 归档）：
   - 逻辑改动要求 **TDD + mutation testing**。
   - Tauri 更新构建不做刚性字节数基线校验，改用宽松下限 + exe 内 `index-*.js` 哈希核验；构建采用 ThinLTO + `codegen-units = 16` + 输入感知前端跳过以加速重编。

---

## 六、2027-01-02 `baiyea` / `renp666` 全量吸收与 CI 踩坑

1. **许可边界红线**：`baiyea/workbuddy2api-ui` 内置 `extensions/third_party/relaykit/`（`QuantumNous/new-api`）为 **AGPLv3**（含 Section 7(b) UI 页脚强制署名）；仅可参考协议语义在 Safe Rust 独立重写，严禁拷贝源码。`renp666/workbuddy2api-ui-me` `0016`（`dsml.go`）明确注明 MIT 移植自 `linguo2625469/workbuddy2api-panel`；`deploy/raccoon2api/` 含非商用限制且旁路多通道与本仓无关。
2. **复用 `wb2a-atrest` 哈希避免 `Cargo.lock` 漂移**：`wb2a-kernel` 未直接依赖 `sha2`，新增 `wb2a_atrest::{sha256_bytes, sha256_hex8}` 即可在不改 `Cargo.toml`/`Cargo.lock` 的前提下生成令牌指纹与确定性 `X-Conversation-ID`。
3. **CI Clippy 版本差异**：GitHub `windows-latest` runner Rust `1.101.0` 比本机 `1.99.0` 更严格，对 `if ... { return false; } true` 报 `clippy::needless_bool`（`daae5f6` 修复 `is_waf_block`）。
4. **Windows NTFS 同 tick 等长覆写缓存陷阱**：单测连续写入等字节长度的 `accounts.json`（如 `cn-a`/`intl-a` ↔ `cn-b`/`intl-b`）可能落在同一 NTFS mtime tick 内导致 `(modified_ns, len)` 未变；测试切池后应显式调用 `cred.read_all_accounts(true)`。
5. **验收基线**：`2778a59`（[Upstream Watch #53280370590](https://github.com/3304711297/workbuddy2api/actions/runs/53280370590) success）→ `daae5f6`（[CI #53280645340](https://github.com/3304711297/workbuddy2api/actions/runs/53280645340) success，Rust 371 / Node 157 / Vitest 23 files 114 tests 全绿）。

---

## 七、2027-01-02 `L0NE-6/WorkBuddy-Daily` / `88lin/workbuddy-auto-signin` 看门与首轮吸收（`9e30edd`）

1. **看门入列与许可红线**：
   - `L0NE-6/WorkBuddy-Daily`（基线 `c5e03d43`，v75，MIT `Copyright (c) 2026 L0NE-6`，附 `NOTICE.md` 使用边界声明不改变 MIT 代码权利）；**严禁引入**其脚本中广泛使用的 `verify=False` / `ssl.CERT_NONE` 关闭 TLS 校验反模式。
   - `88lin/workbuddy-auto-signin`（基线 `66818ae5`，v1.9.0，MIT `Copyright (c) 2026 88lin`，零第三方依赖）；排除无关第三方 `qoder_signin.py` 与赞助商文案。
   - 已登记至 `tools/upstream-sources.json`（活跃看门总计 22 项）与 `THIRD_PARTY_NOTICES.md` §5 / §8.3 / §8.4。
2. **首轮已落地项（`9e30edd`，Safe Rust 独立重写）**：
   - 签到 `code=10001` 四语义拆分（`400` 企业拒签 → `enterprise_not_supported` / 批签 `skipped_enterprise`、`429`「请求处理中」回查、`500`「稍后重试」→ `retryable`、锚定正则或回读确认 `already_claimed`，拒绝 `"已签到失败"`）；`401/403` 优先于业务码；`credit` 为 `0`/缺失时回退累加 `daily_credit + bonus_credit`。
   - `11140` 扫描 `displayTips` 并先排除限流词，再匹配扩展中英文受限词表（保留 `request illegal` 现行 `Content` 语义）。
   - `wb2a-atrest`：`InstallLocation` + `DisplayIcon` 双字段提取去重（修复失效目录遮蔽）、读取 `<base>/activation.record`（`WB-ACTIVATION-1`）优先定位激活版本目录、`run_helper` 剥离全部继承 `NODE_*`/`ELECTRON_*`/`WORKBUDDY_*` 并容忍启动前缀日志行。
   - `src-tauri` 桌面导入补齐迁移后 `workbuddy-desktop-ai.info` 路径（`~/.workbuddy/auth/` 与 `%LOCALAPPDATA%/CodeBuddyExtension/Data/Public/auth/`）并重试 Windows 瞬时文件锁（`PermissionDenied` / error `32`）。
3. **遗留待办（留待真实样本 / 按需后续评估）**：
   - `account.type` 为 `ultimate` / `exclusive` / `enterprise` 时签到路径省略 `X-Enterprise-Id` / `X-Tenant-Id`（`88lin` issue #17，避免 `10001` 企业拒签；先在真实样本核验，不盲改聊天头）。
   - `request illegal` 在 `L0NE-6` 归为账号受限而本仓归为 `Content`，调整前需真实样本与单测核查。
   - 企业账号用量端点 `/v2/billing/meter/get-enterprise-user-usage`（404 回退无 `/v2`，仅凭显式 `enterpriseId`/`enterprise_id`，`limit_num = -1` 表示不限量）。
   - 积分到期批次明细 `/billing/meter/get-user-resource`（区分 `CapacityType=4` 月包清零与 `CapacityType=1` 赠送 30 天到期）。
   - 国际版 5.8.4 `chat_headers` 对照（`X-Agent-*`、`X-Root-Request-ID`、`traceparent`、`b3`/`X-B3-*`、`X-CodeBuddy-Request`，且不发恒定 `X-Session-ID`）、CN 刷新 48-bit 时间戳 `X-Request-ID`、离线 `doctor` 自检面板与 `streak.makeup_dates`（「已补签」而非「待补签」）语义备忘。
4. **工程坑位与验收基线**：
   - **坑位**：在仓库根以外执行 `cargo test --manifest-path` 会跳过 `.cargo/config.toml` 的 `target-dir = "src-tauri/target"`，在仓库根生成未跟踪的 `target/`；应 `cd` 进仓库根运行 Cargo 命令。
   - **验收**：`9e30edd`（[Upstream Watch #53283719036](https://github.com/3304711297/workbuddy2api/actions/runs/53283719036) success 24s、[CI #53283719081](https://github.com/3304711297/workbuddy2api/actions/runs/53283719081) success：Frontend 54s / Rust 2m42s；本地 Rust `375/375`、Node `157/157`、Vitest `23 files / 114 passed`）。待用户手动 `npm run tauri build -- --no-bundle` 构建桌面端。
