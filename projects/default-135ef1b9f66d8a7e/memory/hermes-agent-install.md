---
name: hermes-agent-install
description: hermes-agent v0.21.0 重装完成（2026-09-02）：路径、代理依赖、Studio 已弃、待用户配 API key
metadata:
  node_type: memory
  type: project
  originSessionId: sess_76a3a301-0dc5-444b-9b1a-8b0802281a9c
---

NousResearch hermes-agent v0.21.0 于 2026-09-02 23 时重装完成并验证（doctor --fix 已跑、网关冒烟通过：Turn machinery warmed 8.4s + housekeeping + kanban dispatcher 均正常）。

- 代码：`%LOCALAPPDATA%\hermes\hermes-agent`（git checkout）；数据主目录 HERMES_HOME（用户环境变量）= `%LOCALAPPDATA%\hermes`；旧 `~\.hermes` 里 memories/sessions 为空、无有效数据，仅留作参考（其 config.yaml 含已失效的 4 个 hermes-studio MCP 条目，勿复制）。
- 安装/更新必须走本地代理 `127.0.0.1:3067`：git 克隆与 uv 下载 Python 默认不走系统代理，需 export HTTP(S)_PROXY 后再跑 install.ps1 / hermes update；PowerShell 的 Invoke-WebRequest 走系统代理所以 ZIP 回退能成功，属误导性假象。
- Hermes Studio（D:\hermes studio）已不存在，用户当时拒绝了 AppData 迁移；暂不装，CLI/TUI 即主用法。
- 主模型历史接入记录（⚠️ **2026-12-02 起主力反代已切换为 magpie Antigravity 插件，不固定模型，见 [[user-windows-environment]]**；以下为 2026-09-02 初装时的旧配置）：config.yaml `model: default gemini-3.7-flash / provider custom / base_url http://127.0.0.1:18080/v1 / api_key 取桥接 config.yaml 的 api-keys`；2026-09-02 `hermes -z` 一次性提问真机验证通过。使用前提：cli-proxy-api.exe 桥接进程须在运行。可换模型：claude-sonnet-4-6、gemini-3.6-flash 等（`hermes model`）。auxiliary 仍走 Nous/OpenRouter 未配置，其警告无害。
- **用户偏好 GUI 而非 TUI/CLI，桌面端界面语言已于 2026-09-02 切换为简体中文**：官方 Electron 桌面端已构建并跑通——`hermes desktop` 首跑自动 npm 构建（需代理环境变量），产物稳定路径 `hermes-agent\apps\desktop\release\win-unpacked\Hermes.exe`；桌面快捷方式已改指此 exe（原 CLI 版启动方式作废）。`hermes dashboard` 是浏览器版配置管理页，`hermes serve` 是其无头后端。
- Windows 上游已知 bug：shutdown_watchdog 用 asyncio.start_unix_server 每次启动抛非致命 AttributeError，等官方修。
- **⚠ chrome-devtools-mcp 默认 --disable-extensions（2026-09-03 事故已修复）**：MCP 亲自拉起 Edge 时带 `--disable-extensions`，Edge 退出时把 Preferences 的 extensions.settings 清零 → 用户扩展/脚本"全消失"（数据未删：ScriptCat 数据目录 liilgpjgabokdklappibcjfablkpcekh 18MB 完整、解压版源目录都在）。**修复参数：`--ignore-default-chrome-arg=--disable-extensions`，ZCode 与 hermes 两边 MCP 配置均已加**。恢复：edge://extensions 开发者模式→从原路径重载解压版（ID 按路径哈希，同路径=同 ID=数据自动接回）：D:\extensions\extension(BewlyCat)、better-XiaoHeiHe-main(小黑盒)、LimeStartPage\src(青柠)、Desktop\make-bilibili-great-together\packages\extension\dist(mbgt)。ScriptCat 解压源目录已不存在，需重新下载后做数据迁移（改目录名 liilgp→新ID，涉及 Local/Sync Extension Settings + IndexedDB + Extension State）。
- ~~桌面快捷方式指 CLI~~（已改为 GUI，见上条）。
- **浏览器控制（2026-09-03 定案）**：hermes 挂载 ZCode 同款 chrome-devtools MCP 驱动**日常 Edge**——config.yaml `mcp_servers.chrome-devtools: command cmd + args [/c, npx, -y, chrome-devtools-mcp@1.7.0, --autoConnect, --user-data-dir=<Edge Dev User Data>]`，真机验证通过（开 example.com 取标题）。Windows 下 MCP 命令用 `cmd`+`/c` 包装最稳。每个 Edge 会话浏览器内可能需点一次「允许」。**勿走 CDP 端口路线**：Chromium 136+ 对默认配置目录硬禁 --remote-debugging-port，HKCU/HKLM 的 RemoteDebuggingAllowed 与 DevToolsRemoteDebuggingAllowed=1 均解不开（已实测勿重试；策略残留注册表无害）；Edge 快捷方式补丁已还原；browser.use_real_profile 路线已弃。
- 冒烟提示：网关就绪日志（Starting Hermes Gateway / Turn machinery warmed）写入 `%LOCALAPPDATA%\hermes\logs\gateway.log`，不进 stdout，验证时看文件别盯终端。
- **配额监控微服务 (token-stats plugin)**：
  - 本地微服务由 `desktop-plugins\token-stats\fetch_quota.py --serve` 驱动，监听 `127.0.0.1:18088/quota`；
  - 若在桌面端看到「刷新配额失败：本地微服务未响应」报错，说明 18088 端口的 Python 微服务意外退出或端口挂起；
  - 启动方式：通过 `service\quota_service.vbs` 静默后台拉起，或以 `pythonw.exe fetch_quota.py --serve` 启动。
- **Edge 起不来=锁占用排查法（2026-09-03 实战）**：hermes 测试中断曾遗留 ①孤儿 chrome-devtools-mcp node 进程群、②无头 Playwright Chromium（进程名 chrome.exe、带真实 Edge User Data，Get-Process msedge 扫不到！）占住 `Edge Dev\User Data\lockfile` → Edge 静默秒退无窗口。修复：杀 ms-playwright/chrome-devtools-mcp 相关进程 → 删 lockfile 与 DevToolsActivePort → 重启 Edge。定位占用者用 handle.exe（live.sysinternals.com 下载，已存 D:\temp\handle.exe）。
- **ZCode 插件与 MCP 全量生态打通（2026-09-03）**：
  - Hermes 原生智能体插件（`%LOCALAPPDATA%\hermes\plugins\`）规范化接入：`desktop-commander`, `superpowers`, `serena`, `context7` 4 个插件全部就绪且由 Hermes 插件系统集中管理生命周期（GUI「插件」设置页直接可视化控制）。
  - Skills 结构化分类管理（`superpowers` 11 项、`zcode-custom` 7 项；移除冗余散装 github 技能，直接使用 Hermes 内置全功能 `software-development/github` 技能）。Hermes 与 ZCode 完全共享同等工具与方法论能力。
- **Hermes 检查更新网络代理与 Schannel 报错修复（2026-09-03）**：
  - 现象：Hermes GUI 弹窗「无法检查更新，请检查网络连接后重试」或 `schannel: server closed abruptly`。
  - 根因：Windows Schannel 通过本地 HTTP 代理握手易重置 + Git 全局/仓库未绑定代理 + 用户环境变量缺失。
  - 修复：①`git config --global http.sslBackend openssl`（切换 OpenSSL 后端防 TLS RST）；②`hermes-agent` 仓库配置 `http.proxy http://127.0.0.1:3067`；③设置 Windows 用户环境变量 `HTTP(S)_PROXY=http://127.0.0.1:3067`。实测 `hermes update --check` 100% 成功。
- **Hermes 自动更新报错退出码 1 根因与修复（2026-09-04）**：
  - 现象：Hermes Desktop 启动时弹出错误对话框：`Error: Hermes update did not finish. Update failed (exit 1)... Details: desktop-update-handoff.log`。
  - 根因：`desktop-update-handoff` 调起的 `hermes update` 在执行 `git fetch origin main` 时，因走代理 `127.0.0.1:3067` 的公共出口 IP 对 GitHub 匿名请求过多，遭遇 GitHub HTTP 429 限流（`The requested URL returned error: 429`）。因不是 401 认证挑战，Git 不会主动调起凭据助手，直接报错退出。
  - 修复：
    1. 配置 `git config --global url."https://3304711297@github.com/".insteadOf "https://github.com/"`，强制所有发往 GitHub 的 Git HTTPS 请求带上 GitHub CLI 用户身份 `3304711297`，直接享有独立认证高额度，彻底规避匿名代理 IP 429 限流。
    2. 执行 `hermes update --yes --gateway --force --branch main --keep-stash`，代码已平滑更新至最新 commit `f1ccf436a2`，前端 Web UI 构建完成，技能与网关已正常重启。
- **Hermes 更新弹窗「关闭其他进程以更新 Hermes」排查与处理（2026-09-04）**：
  - 现象：更新过程中弹窗警告：`关闭其他进程以更新 Hermes · Hermes 无法安全地自动关闭这些进程。请关闭拥有这些进程的应用、终端或服务，然后重试更新`，技术详情指向 `pythonw.exe (PID 4032) ... fetch_quota.py --serve`。
  - 根因：更新安装器需要覆盖更新 `hermes-agent\venv` 下的依赖与执行模块，但后台常驻的配额服务或辅助脚本（如 `fetch_quota.py`）仍在运行并独占句柄，触发 Windows 进程文件锁，导致更新器出于安全策略暂停并弹出拦截。
  - 处理：任务管理器或命令行 `taskkill /F /PID <pid>` 结束占用进程，再执行更新即可；当手动 `hermes update` 已经执行完成并显示最新（`f1ccf436a2`）后，该弹窗仅为历史残留阻断提示，直接点击「暂不」或「×」关闭即可。
- **Hermes 桌面更新拦截「关闭其他进程以更新 Hermes」根治与常驻进程隔离铁律（2026-09-06 彻底闭环）**：
  - 现象：点击桌面更新无反应，或弹窗提示「关闭其他进程以更新 Hermes」，详情显示某个 `pythonw.exe (PID ...) <常驻守护脚本>`，且界面仅有「暂不」按钮（点击即取消）。
  - 根因：更新前置探针 `python -m hermes_cli._scan_venv_blockers` 扫描到开机启动项与常驻守护脚本借用了 Hermes 自身的解释器（`hermes-agent\venv\Scripts\pythonw.exe`），Windows 底层文件锁导致更新器判定 `blocked: true`。
  - 根治措施：
    1. 进程环境彻底隔离：把开机自启脚本与本机常驻守护脚本（`Startup\*.vbs`、`quota_service.cmd`、`agent_guard.py` 等）的解释器全部改为 Hermes venv **之外**的独立解释器/虚拟环境，终止旧进程后重启；
    2. 探针验证：`python -m hermes_cli._scan_venv_blockers` 返回 `{"ok": true, "blocked": false, "processes": []}`，阻断彻底归零；
    3. 【架构铁律】：Windows 下任何开机自启、常驻后台守护或辅助微服务，严禁借用 `hermes-agent\venv` 解释器，必须严格使用独立 Venv，确保 Hermes 自身 Venv 零占用以支持热更新。

- **Hermes 桌面更新误报「The updated Desktop executable is missing」(exit 8) 根因与排查（2026-09-08）**：
  - 现象：Hermes Desktop 后台自动更新完成后（更新日志显示 code updated to `520e63661c` v0.21.1、deps checked、cua-driver 0.24.0、gateway cold-start 重启成功、`hermes update exit code: 0`），随后抛出 `verify! RuntimeError: The updated Desktop executable is missing`，退出码 8 并弹出「Failed to update」窗口；后台 PowerShell 进程（PID 7048 等）仍挂起运行。
  - 根因：commit `520e63661c` 新增了 `desktop_update_verify.py` 完整性校验，但在 `scripts/desktop-update/windows.ps1` 第 1609 行硬编码调用了 `verify_windows_desktop_update(Path.cwd())`。因 Desktop 启动 `windows.ps1` 时的 working directory 是 `%LOCALAPPDATA%\hermes`（`HERMES_HOME`）而非仓库根目录 `hermes-agent`，校验逻辑在当前目录下找 `apps/desktop` 找不到导致误报；实测手动传入真实项目路径 `%LOCALAPPDATA%\hermes\hermes-agent` 校验 100% 静默通过，`Hermes.exe`（214MB）与 unpacked 资源完好无损。
  - 进程挂起机制：校验报错后脚本进入 `Show-ErrorFinale` 的 WinForms 循环，有 5 分钟超时限制（`$deadline = (Get-Date).AddMinutes(5)`），用户点击 Close 或超时后脚本会自动调用 `Start-DesktopRelaunch` 拉起 Desktop。
  - 修复方案：修改 `windows.ps1` 第 1609 行将 `Path.cwd()` 改为 `Path(r'''$InstallRoot''')`，避免下次后台更新再次因工作目录不一致误报。

- **Hermes 端无 ZCode 式「配置静默丢弃」风险（2026-09-05 排查）**：ZCode 曾因 cli/config.json 的 provider.npm 字段触发 schema 拒绝、整份配置被静默丢弃（见 [[capability-upstream-watch]]）；对照排查 Hermes 端——config.yaml 无任何 npm 类字段，`hermes doctor` 全项通过（仅浏览器工具 2 个既有 npm 依赖漏洞与若干可选系统依赖警告，与配置校验无关）。结论：该雷区为 ZCode CLI 专属，Hermes 端无需处理。
- **Hermes 双检出架构与更新流水线（2026-10-16 定案，详见 [[hermes-update-workflow-and-benchmarks]]）**：
  - 单检出（2026-11-04 起）：`%LOCALAPPDATA%\hermes\hermes-agent` 同时承载 CLI 托管运行时与桌面端构建；原并行的 `%USERPROFILE%\hermes-agent-src`（4.1GB 完整克隆）已删除，勿重建。
  - 更新 SOP：通过 PowerShell 预检脚本提前使用 `cat-file --batch-check` 预热 20 个启动关键文件（`_UPDATE_CRITICAL_FILES`），积压 > 1500 提交时批量 fetch；手动更新去除 `--keep-stash`；随后拉取桌面源码执行 `npm --prefix apps/desktop run pack`。

**Why:** 安装两次失败均因 git/uv 不走系统代理，且坏了的旧 checkout 会被安装器整目录移走导致运行时丢失；记住这些可避免重复踩坑。
**How to apply:** 任何 hermes 安装/更新/克隆 GitHub 的命令前先 export 代理变量；检查 hermes 状态看 logs\gateway.log 与 gateway_state.json（进程核对 tasklist）。相关：[[user-windows-environment]]
