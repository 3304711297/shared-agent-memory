---
name: hermes-antigravity-orchestration-research
description: Hermes 指挥本机 Antigravity CLI（agy）方案调研：官方条款与风控矛盾、A2A 评估、MCP 包装选型与本机环境核验
metadata:
  type: project
---

# Hermes 指挥 Antigravity 执行任务 — 方案调研与决策锚点（2026-12-07）

## 研究目标与硬约束

- 目标架构：Hermes 作为主导指挥官，本机 Google Antigravity（`agy.exe`）作为实际执行任务的下级 Agent。
- 合规前提：必须是 Google 官方允许的方式，不走未经许可的第三方反代链路。

## 本机环境实测（2026-12-07）

- **官方 CLI 二进制**：`%LOCALAPPDATA%\magpie-agy-cli\agy.exe`（v1.5.25，Authenticode 签名有效，`CN=Google LLC`），未加入系统 `PATH`。
- **IDE 客户端**：`%LOCALAPPDATA%\Programs\antigravity\Antigravity.exe`（v44.9.1 / appVersion 2.38.0）；`resources\bin\language_server.exe` 含内部 `agentapi` 子命令，不作为外部编排入口。
- **账号与模型**：`agy usage` 显示已登录（周剩余 99% / 5 小时剩余 99%）；`agy models` 返回 `gemini-4-hydrogen-{low,medium,high,xhigh}`。
- **Windows headless 实测行为**：
  - CLI 日志显示 `auto mode is unavailable, falling back to default`。在 `default` 模式下，headless（`agy -p`）遇到需审批的操作会执行 soft-deny（退出码仍为 `0`，仅在 `stderr` 提示）。
  - 实测两次 `agy -p ... --output-format json` 均成功执行并返回结构化 JSON（纯问答 2.98s；文件写入 + shell 执行 11.62s）。

## 官方合规边界核验（存在文字条款与官方人员口径冲突）

1. **现行条款原文与 FAQ（文字允许）**：
   - `https://antigravity.google/terms/` 第 6 节与 `https://antigravity.google/docs/faq/` 明确**允许**通过受支持接口运行未修改的 Antigravity harness：`agy acp`（ACP 封装）、`agy -p` headless 模式（原文包含 *"calling it as a tool or subagent from another harness"*）。
   - **明确禁止**：提取或复用 Antigravity OAuth token 到第三方软件；修改/绕过 runtime 或将其包装为外部 agent loop 的裸模型代理（raw model proxy）；多用户共享/池化/转售额度。
2. **官方人员答复（消费者 OAuth 存在封号风险）**：
   - GitHub `google-antigravity/antigravity-cli#1493`（2026-11-12）与 Google 开发者论坛（2026-11-09）的官方人员答复均表示：在消费者登录（`oauth-personal`）下，即使通过子进程调用未修改的 `agy acp` / `agy -p`、不提取 OAuth token 且仅单人自用，将其作为第三方 coding agent 或自主编排器的后端 worker 仍违反 §6 并可能触发自动封号；无争议的合规途径是使用 `GEMINI_API_KEY`（`~/.gemini/antigravity-cli/settings.json` 配置 `"modelProvider": "gemini"`）或 Google Cloud ADC（`agent-platform`）。
3. **绝对禁区**：不可把 `agy` 接成 Hermes 的模型推理 provider（直接命中条款禁止的 raw model proxy）。

## A2A 与生态主流方案评估

- **A2A 路线不适用**：Antigravity 原生不提供 A2A 服务端（无 `/.well-known/agent-card.json`）；现有第三方 A2A 桥（`a2a-antigravity`、`a2a-serve`）全部要求 `GEMINI_API_KEY` / Vertex ADC，且 `a2a-serve` 不支持 Windows。Hermes 侧 `config.yaml` 中 `platform_toolsets.cli` 已启 `a2a`（`hermes tools list` 显示启用），但在当前桌面会话中未向模型暴露 `a2a_*` 工具（且 `hermes tools list --platform desktop` 报未知平台）。
- **社区主流方案 = stdio MCP 服务器包装官方 `agy`**：
  - Hermes 原生 MCP 客户端（`config.yaml` 的 `mcp_servers`）在本机已正常启用，运行环境 venv 已自带 `mcp` Python 包。
  - **首选候选：`tphakala/agy-mcp`**（Go，生态最成熟：提供 `agy_run`/`agy_run_sync`/`agy_status`/`agy_wait`/`agy_cancel`/`agy_usage`/`list_models`/`list_agents`/`list_sessions`，支持 Windows prebuilt zip 与 Job Objects 进程树管理，默认启用 `--dangerously-skip-permissions`，支持 `AGY_MCP_AGY_PATH` 指定非 PATH 二进制）。
  - **备选参考**：`houyhlouis/antigravity-mcp`（Python 纯标准库走 `agy acp`，支持双向问答与 worktree）、`a4amk/agy-agent-mcp`（Node，含编辑范围审计）、`andreilungeanu/agy-delegate-mcp`（Node，支持 plan/steer/MCP Tasks）。
  - **Hermes MCP 环境变量注意事项**：Hermes 启动 stdio MCP 子进程默认仅继承 `PATH`、`HOME`、`USER`、`LANG`、`LC_ALL`、`TERM`、`SHELL`、`TMPDIR` 及 `XDG_*`，其余变量（如 `AGY_MCP_AGY_PATH`）必须显式写进 `mcp_servers.<name>.env`。

## 阶段结论与未决事项（下次继续时的锚点）

- **用户已拍板**：
  1. `a2a` 暂不接入（先不动）。
  2. Antigravity 执行权限策略设为**全放开**（`--dangerously-skip-permissions`，不做工具/命令限制）。
- **待用户后续拍板**：
  1. 认证路线选择：继续用消费者订阅 OAuth 配合 MCP 包装（按现行条款 §6 原文，但需自担官方人员所述风控风险），还是改配 `GEMINI_API_KEY`（`modelProvider: gemini`）彻底规避消费者条款限制。
  2. 是否正式安装 `tphakala/agy-mcp` 写入 `config.yaml`，以及是否改用官方安装器在 `%LOCALAPPDATA%\agy\bin` 另装干净 `agy` 副本。

**Why:** 该研究涉及条款文字与官方人员口径冲突、A2A 对 Windows/订阅额度的不可行性、以及 Windows 下 `auto` 模式不可用与 Hermes MCP 环境隔离等实测细节，未落地安装前暂缓结束会话；记录可防止下次重启调研时重复踩坑与重复消耗额度试错。

**How to apply:** 用户下次重启「Hermes 指挥 Antigravity」任务时，直接读取本专题确认已拍板项（不用 A2A、全放开权限）并请用户对上述两条待决项二选一后即可安装配置。
