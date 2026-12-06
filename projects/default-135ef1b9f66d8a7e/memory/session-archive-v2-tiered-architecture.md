# 会话归档系统架构演进 (v2.0 → v3.0 对齐 Magpie 排版与清洗规范)

> 状态：生效中 (2026-09-23 v2.0 落地；2026-12-06 v3.0 全面对齐 Magpie 布局与数据清洗)  
> 归档私有仓：`3304711297/shared-agent-sessions`

---

## 一、 演进脉络

- **v2.0 (2026-09-23)**：确立 L2 `<sid>.jsonl` 唯一历史真源、OpenViking 风格 L0 (`.abstract.md`) / L1 (`.overview.md`) 分层摘要、`meta.json` v2 及自动化一键归档与 `os.replace` 原子 SQLite 快照。
- **v3.0 (2026-12-06)**：全面对齐 `yetone/magpie` 会话查看、清洗、Markdown 导出与视觉布局，解决死行（rewind/compacted/hidden/连续模型空消息重复）污染、大会话卡顿、静态目录浏览受限问题。

---

## 二、 核心架构规范 (v3.0)

1. **唯一历史真源与完整字段扩展**：
   - `<sid>.jsonl` (L2) 为**唯一历史真源**（包含 `sessions` 元数据、`messages` 完整行与 `model_usage` 分模型用量表），永远保持无损。
   - 派生物（`.abstract.md`、`.overview.md`、`meta.json`、`<sid>.md`、`catalog/index.json`、`catalog/YYYY-MM.json`、`README.md`）均由 `python tools/rebuild_catalog.py` 全量无损重建（同时覆盖 `YYYY/MM/*/*.jsonl` 与根目录旧 `local-*/*.jsonl`）。
   - 全部 `local-*` 会话（含历史存量）均按 `started_at` 统一归入 `YYYY/MM/<sid>`；`rebuild_catalog.py` 同步回填 `manifest.jsonl`，`rebuild_readme()` 并做 `catalog`/`meta.json`/`.jsonl` 与 `path` 多重兜底，避免回退至 `## 未识别`。
2. **Magpie 同款消息清洗与 Turn 结构 (`upload_session.py`)**：
   - **行清洗 (`clean_hermes_messages`)**：过滤 `active=0` 与 `display_kind='hidden'`，丢弃无文本无工具调用的纯元信息 assistant 空行，并对同 `role` 相邻且语义完全一致（`content`、`reasoning`、`tool_calls`）的重试重复行去重。
   - **结构切分 (`hermes_parts` / `parts_to_turns`)**：识别 `\x00json:` 编码结构块（`thinking` / `text` / `tool_use` / `tool_result` / `image`），自动按 compaction handoff 分界切分上下文摘要与真实用户提问；将每轮聚合为 `你提问 head → ▸ N 个步骤折叠 → 助手最终答复`。
   - **索引丰富化**：`catalog/index.json` 与 `meta.json` 增补 `cwd`、`cleaned_messages`、`turns`、`last_activity_at`、`models`（含分模型 `input`/`output`/`cache_read`/`reasoning`/`calls`）与聚合 `tokens`。
   - **L0/L1 精简保留**：继续保留并展示 L0 (`Intent`/`Result`) 与 L1 (`files_changed`/`validations`)。
3. **Magpie 风格 Markdown 与双模式导出**：
   - 静态 `<sid>.md` 采用 Magpie 风格排版：`## User` / `## Assistant`、`<details><summary>Thinking|Tool result|Context</summary>` 折叠块、`**Tool call: name**` + JSON 代码块、自适应围栏长度（`_fenced` 避免内嵌三反引号冲突）、单段 8000 字符安全截断与真源提示。
   - 查看器支持 **整段会话** 与 **仅对话消息**（`only_said=True`，仅保留用户和助手发言）双模式导出，在本地服务模式（`/api/markdown?sid=...&only=said|all`）与纯静态/目录直读模式下均可直接生成下载。
4. **Magpie 对齐本地查看器 (`viewer/index.html` + `tools/view_sessions.py`)**：
   - **零外部 CDN 依赖**：纯内置样式与 SVG，离线即开；同时支持 HTTP 服务 (`python tools/view_sessions.py [--port 8999] [--no-open]`) 与浏览器「📂 本地打开」(`showDirectoryPicker`) 纯本地直读仓库目录。
   - **目录分组树 + 双层展开**：按 `cwd` 目录名分组（临时/系统路径折叠至「其他文件夹」），点击行展开内联 `.sess-detail`（时间、`cwd`、会话 ID、`hermes --resume` 快捷复制、分模型用量、L0 摘要与 L1 折叠详情），点击「显示对话」打开居中宽模态框 `sess-sheet`，带 `i / N` 轮次指示与 `顶部 / 上一轮 / 下一轮 / 底部` 导航、延迟渲染步骤折叠、`brief` 三行微折与 400k 字符分块加载。
   - **正文搜索与高亮跳转**：服务端 `/api/search` 带 `(mtime_ns, parts)` 内存缓存并返回片段高亮，点击命中卡片直达对应轮次并在转录区高亮定位。
5. **健壮性安全加固**：
   - 保持废除 `wal_checkpoint(TRUNCATE)`、SQLite 快照 `os.replace` 原子校验、path-scoped 精确 staging；`renderMarkdownSafe` 先对全部输入执行 HTML 实体转义并限制链接协议后再生成结构标签。
