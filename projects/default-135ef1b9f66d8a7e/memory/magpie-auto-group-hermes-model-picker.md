---
name: magpie-auto-group-hermes-model-picker
description: Magpie 自动路由组（auto/*）关闭决策，以及 Hermes 桌面模型菜单同名重复与缓存刷新机制（2026-12-07）
metadata:
  type: project
---

# Magpie 自动路由组与 Hermes 模型菜单同名排障（2026-12-07）

## 用户拍板（持久偏好）

- **不使用自动路由与 `auto` 组**：已执行 `D:\magpie\magpie.com group auto off`（在 `%USERPROFILE%\.config\magpie\providers.json` 写入 `"noAutoGroups": true`），关闭 Magpie 自动发现生成的 `auto/<model>` 路由组。
- CLI 注意：Windows 下 Magpie 控制台命令入口为 `D:\magpie\magpie.com`（`magpie.exe` 为 GUI/托盘应用）；如需恢复可用 `magpie group auto on`。

## Hermes 模型菜单出现“两个相同模型（一个带 XHIGH、一个不带）”的成因链路

1. **Magpie 自动生成 `auto/<model>` 路由组**：只要两个及以上提供商同时提供同一模型（即使其中之一在 `%USERPROFILE%\.config\magpie\settings.json` 的 `hiddenModels["*"]` 中被隐藏，例如 `agy-cli/gemini-4-hydrogen` 与 `gemini-web/gemini-4-hydrogen`），Magpie 默认会自动生成智能路由组 `auto/gemini-4-hydrogen`（`routing: smart`，支持 `low`/`high`），并通过 `http://127.0.0.1:3425/v1/models` 对外暴露；仅单个提供商拥有的模型（如 `gemini-web/gemini-4-neon`）不会生成 `auto/*` 组。
2. **Hermes 剥离 `/` 前缀导致渲染同名**：Hermes 桌面端 `apps/desktop/src/lib/model-status-label.ts::modelBaseId()` 会截掉最后一个 `/` 之前的内容，使 `auto/gemini-4-hydrogen` 与 `agy-cli/gemini-4-hydrogen` 都显示为 `Gemini 4 Hydrogen`。
3. **思考档位角标来源差异**：`%LOCALAPPDATA%\hermes\ui-preferences.json` 的 `hermes.desktop.model-presets` 为 `agy-cli/gemini-4-hydrogen`（及 `gemini-web/gemini-4-neon`）记录了 `effort: "xhigh"`，渲染为 `XHIGH` 角标；`auto/gemini-4-hydrogen` 无预设且本身只广告 `low`/`high`，故不带角标。
4. **`magpie` 与 `magpie-anthropic` 两分组均列出全量模型**：Magpie 在 `%LOCALAPPDATA%\hermes\config.yaml` 分别写入 `providers.magpie`（`api_mode: chat_completions`，`base_url: http://127.0.0.1:3425/v1`）与 `providers.magpie-anthropic`（`api_mode: anthropic_messages`，`base_url: http://127.0.0.1:3425`）。由于二者均配置了非空 `api_key` 且 `discover_models` 默认为 `true`，`hermes_cli/model_switch_providers.py::discover_endpoint()` 会用 `/v1/models` 实时探测结果（及 `%LOCALAPPDATA%\hermes\provider_models_cache.json` 中 `custom:http://127.0.0.1:3425/v1#<fp>`、`custom:http://127.0.0.1:3425#<fp>` 两条缓存）覆盖 `config.yaml` 里按协议拆分的局部 `models:` 列表；叠加 `model-visibility.ts::resolveVisibleKeys()` 对未入 `known-models` 新模型的自动放行，两分组下均会同时显示全部 `/v1/models` 项。

## 生效与缓存刷新

- 执行 `D:\magpie\magpie.com group auto off` 后，Magpie 会立即从 `/v1/models`（及 `/models`）与 `%LOCALAPPDATA%\hermes\config.yaml` 中移除 `auto/gemini-4-hydrogen`。
- 若 Hermes 桌面端仍在 1 小时缓存 TTL 内（`for_picker=True` 默认走 `cache_only` 读盘缓存），可在桌面菜单点击 **刷新模型**（触发 `model.options` `refresh: true`），或调用 `hermes_cli.models.cached_fetch_api_models("magpie", url, api_mode=..., headers={"User-Agent": "hermes-agent"}, force_refresh=True)` 定点刷新上述两条 `custom:...` 缓存。

**Why:** 避免后续排查 Hermes 桌面端重复模型名或重新启用 Magpie 自动路由组时重复定位 `auto/*` 生成逻辑、前缀剥离规则与 1h 磁盘缓存覆盖机制。

**How to apply:** 维护 Magpie 网关或 Hermes 模型菜单显示异常时，保持 `noAutoGroups: true`；遇到“不同真实 ID 渲染成同名”先查 `http://127.0.0.1:3425/v1/models`、`magpie.com groups` 与 `provider_models_cache.json`，修改上游列表后记得刷新对应 `custom:` 缓存。
