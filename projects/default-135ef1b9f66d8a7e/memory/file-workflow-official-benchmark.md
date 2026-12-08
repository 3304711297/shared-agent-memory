---
name: file-workflow-official-benchmark
description: 官方读文件流四件套与 2026-09-13 实测对比结论
metadata:
  type: reference
---

Hermes 官方文件流（tools-reference / context-references）：`read_file` 分页（offset/limit，~100K 截断 + next_offset，Office/ipynb/PDF 自动抽文本）→ 先 `search_files` 定位再读 → 终端禁 cat/head/tail/grep/rg/find/ls → 3 步以上带过滤的批量走 `execute_code` → CLI 限定 `@file:L1-L2` / `@folder:` / `@diff`（桌面端不可用）→ 移动/复制无原生工具，走 terminal mv/cp。

2026-09-13 实测（代码按 4 chars/token 估算）：小文件（39KB / 764 行）行号开销 +7.5%（约 +750 token），单次小读旧方式反而更省；大文件（4.6MB）全量注入约 1.16M token vs 截断约 25K token，相差约 46 倍。搜索同引擎 ripgrep：`rg -c` 纯计数最瘦，定位 + 精读 `search_files` 一次到位。批量任务 `execute_code` 单次 0.03s vs terminal + python 89ms，N 步链差距按步数放大。

2026-12-08 `agy-cli`（`magpie-agy-bridge`）运行时补充核验：虽然 Hermes 原生 `read_file` 放宽至 `DEFAULT_READ_LIMIT = 2000`、`100_000` 字符（且 `results.py` 将 `read_file` 的阈值设为 `inf`，不受 `config.yaml` 中 `tool_output.max_bytes: 8000` 截断，仅 `>512KB` 且 `limit > 200` 时提示分页），但在 `agy-cli` 桥接会话中存在两层额外限制：① `agy-cli` 内置 `<efficient_code_reading>` 提示词要求先定位再按 ≤150 行块读取（>200 行不整读）；② `agy-cli` 的 MCP 包装层会在 **9,824 字节**（约 9.8KB）处对 `mcp_ide-tools_read_file` 等返回值做中段截断（仅留头尾，完整输出落盘至 `.system_generated/steps/*/output.txt`）。实测对 43 行 / 13.5KB 的 `SOUL.md` 整读即被截去中间 3,935 字节。权衡结论：精准修改场景下分片读最省 token；但若需通读全文且串行小页翻读，会因多轮往返重复喂入对话历史而显著增加延迟与输入 token。平衡策略为单次 `limit` 控制在 **150–250 行（≤9KB）** 避开 MCP 截断，并在需要完整阅读中等文件时**同轮并行发出多段 `offset` 读取**。

Why: 大文件截断是生死线；小读行号税是自愿交的保险费，防一次百万 token 级手滑；`agy-cli` 环境下并行小分片则是在 9.8KB MCP 硬截断与多轮历史重复开销之间的最优折中。
How to apply: 常驻规则已进 SOUL / USER（2026-09-13）与内置 `MEMORY.md` / `hermes-agent` 技能（2026-12-08）；`@引用` 相关写法只在 CLI 会话生效，桌面会话不写。
