---
name: hermes-desktop-gateway-python-process
description: 为什么启动 Hermes Desktop 会拉起 python.exe 且退出 Hermes 后不退出——它是独立脱离的本地 gateway daemon，正确停止方式与诊断命令
metadata:
  type: reference
---

# Hermes Desktop 的 python 进程：本地 gateway 守护进程

## 现象
启动 Hermes Desktop 后系统多出一个 python.exe；退出 Hermes 后它继续运行（还能继续跑 cron / 收消息 / 跑未完成的 turn）。

## 它是什么
- 桌面端不内嵌 agent，而是执行 `hermes gateway ensure --json` 启动/附着本地 gateway。
- 实际进程：`%LOCALAPPDATA%\hermes\tools\python-3.14.9+20261021-win32-x64\python.exe %LOCALAPPDATA%\hermes\hermes-agent\hermes_cli\main.py gateway run --quiet`。
- Windows 以 detached/breakaway 方式启动（CREATE_NEW_PROCESS_GROUP + CREATE_BREAKAWAY_FROM_JOB + 隐藏控制台），故意脱离父进程与 Job Object，所以关掉 Electron 不会带走它。

## 为什么退出 Hermes 不退出（设计如此）
- 源码注释明确：`apps/desktop/electron/main.ts`「Closing Desktop never stops the detached gateway」；`quit-guard.ts`「The local profile gateway is attached, not owned」；`local-gateway.ts`「Only the bounded CLI client is ours. Never retain/kill its detached owner.」
- 目的：cron 调度、webhook（127.0.0.1:8644）、消息平台适配器、在途 turn 在关窗后继续；下次开 Hermes 直接附着，秒开。
- 桌面端退出只断开 WS（`tui_gateway.ws: ws closed ... client_disconnect`），随后 gateway 心跳、cron ticker 仍继续写。
- 没有「关 Hermes 就停网关」的配置开关。`gateway.scale_to_zero.idle_timeout_minutes` 只服务 Fly/NAS 托管休眠（需 `HERMES_SCALE_TO_ZERO` 环境戳 + relay + wake URL）；`gateway.unmanaged_idle_exit_seconds` 只对 CLI 以 `--idle-exit` 启动的网关生效；Desktop 启动的是 full gateway，不带 `--idle-exit`。

## 处置
- 查看：`& "$env:LOCALAPPDATA\hermes\hermes-agent\.hermes\bin\hermes.exe" gateway status`
- 停止：`& "$env:LOCALAPPDATA\hermes\hermes-agent\.hermes\bin\hermes.exe" gateway stop`（优雅 drain，写干净的 lifecycle）
- 不要直接 taskkill python：会跳过 shutdown 清理，留下 `gateway_state.json` 仍写 running 的陈旧状态，下次启动 `gateway.log` 报 `Previous gateway life ... exited UNCLEANLY`，并触发 state.db 完整性复查。历史上绝大多数「unclean exit」都是关机/强杀所致。

## 排查证据（2026-12-26 实例）
- 12:53:40 Hermes 退出；12:53:40 `gateway_state.json` 仍 running；12:54:03 `state/gateway.heartbeat` 更新；12:54:07 cron ticker 仍写；12:54:04 `agent.log` 仍有状态池统计。
- 之后进程消失但无 Shutdown 段日志，`gateway status` 报 stale gateway_state.json（进程已不在、状态仍 running），属于被强杀而非 gateway stop。
