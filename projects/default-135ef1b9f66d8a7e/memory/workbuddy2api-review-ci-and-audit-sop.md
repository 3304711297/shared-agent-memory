---
name: workbuddy2api-review-ci-and-audit-sop
description: WorkBuddy2API 全量四门禁验证、BrowserSkill (bsk) 免附件 GitHub 驱动 ChatGPT 复审收口 SOP，以及 Windows 1-ULP 浮点抖动 / 15.6ms 调度抖动冻结单调时钟 / Half-Open 探针释放 / contextlib.nullcontext / Rust 原子写清理校验坑位沉淀
metadata:
  type: project
---

# WorkBuddy2API 工程验证、CI 稳定化与免附件双模型复审 SOP（2026-12-08）

## 一、WorkBuddy2API 本地全量验证与工作树规范

### 1. 必跑门禁清单（代码改动后全跑）
在 git-bash 环境下，必须使用虚拟环境 Python（默认 `python -m pytest` 缺 `pytest`），切入 `src-tauri` 用 `cd src-tauri && cargo ...`：
1. `.venv/Scripts/python.exe -m pytest tests/ -q`
2. `.venv/Scripts/python.exe tests/run_isolated_tests.py`（禁网/无 DNS/临时隔离目录门禁）
3. `.venv/Scripts/python.exe scripts/check_premarked_sync.py`（锁定 `GPT_FALLBACK_MAP` 与 `GPT_PREMARKED` 键集一致）
4. `npm run check && npm run build && npm test`（`svelte-check`、`vite build`、`node --test tests/*.test.js`、`vitest run`）
5. `cd src-tauri && cargo check --locked && cargo test --locked --quiet`

### 2. 操作禁忌
- **绝不执行桌面打包**：禁止 `npm run tauri build` / `cargo tauri build`（由仓库主按需手动构建）。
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
**How to apply:** 后续对 `workbuddy2api` 做代码改动或审校收口时，先跑全上述四门禁（禁触 `8787` 与打包命令），时间敏感测试优先通过 `monkeypatch` 冻结单调时钟或对实时差值上界加 `1ms` 容差，复用 `try...finally` + `stream_entered` 探针释放模式，并按本 SOP 用纯文本 SHA + CI Run 通过 `bsk` 向 ChatGPT 发起终端核对。
