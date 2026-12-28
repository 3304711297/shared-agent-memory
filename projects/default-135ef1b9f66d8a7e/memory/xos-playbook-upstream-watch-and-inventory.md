# xos-playbook：上游迁移、看门分支与清单核查机制

## 仓库事实

- **当前真源（2026-12-18 迁回主仓，2026-12-21 切回 `main`）**：原独立仓 `imribiy/xos-playbook` 已撤下并返回 404（留档于 `tools/upstream-sources.json` `retired.xos-playbook`），作者已将其合并回 `imribiy/XOS` 的 `Source/Playbook/` 目录，并拆分为 `Configuration/custom.yml` + 31 个 `Configuration/xos/*.yml`（`!task` 子文件递归展开）。
- **当前跟踪分支是 `main`**（原 `dev` 分支已随 `v1.1.8–v1.1.10` 合入 `main` 后删除；当前复核基线 `main @b1f1886` / Release `v1.2.0` / Playbook `V0.831`，864 条动作全部 `reviewed`，2026-12-28 Issue #22 收口）。
- 历史记录：2026-11-20 初版全量审计针对 `imribiy/xos-playbook` `dev @0ed60c3`（当时约 1750 行、808 个动作、`Executables/` 13 个脚本），当时 `main` 尚未包含 `WaitToKillServiceTimeout=2000`、`HiberbootEnabled=0`、`ReservedStorage.ps1`。
- 作者 ABI：`xos-beta`（beta 构建）、`xos-toolkit`（`Source/ToolkitRs/`，逐项应用/撤销的桌面工具与 ISO 构建器）。

## 已吸收 vs 不吸收

已吸收（tweakbyjie）：TimerCoalescing、PageCombining（本仓 MMAgent 口径更严）、GPU TdrDelay（2026-11-20 跟随上游 10→12）、DWM 滚轮、PCIe MSI（含删除 `Affinity Policy\DevicePriority`）、每接口 `TcpAckFrequency/TCPNoDelay` + 网卡/PCI/USB 节能关闭（仅有线+插电、只改已存在 DWORD、还原删值）、菜单 20（B 组安全削弱 27 条拆 13 项逐项开关）、菜单 21（第 4 节 6 项偏好）。

明确不吸收：`PowerThrottlingOff`/`EnergyEstimationEnabled`、任务栏悬停 250ms + `SmoothScroll=0`、Segment Heap（上游把值名写成含空格的 `Segment Heap`，系统不识别，正确形态是子键下的 `Enabled`）、Reserved Storage（A35，`ReservedStorage.ps1` 的 `ActiveScenario` 残留重试修复仍属范围外）、Windows Update 模式切换/ISO 构建器/硬编码默认值表（本仓以写入前实测快照还原），以及所有破坏性/安全削弱项（`Set-ProcessMitigation -SYSTEM -Disable`、`acpiex Start=4`、批量禁服务与计划任务）。

历史基线审计计数（初版 `dev @0ed60c3`，808 动作）：已采纳/覆盖 33；未采纳 775（A 破坏性 431、B 安全削弱 27、C 范围外 123、D 无依据/重复/无效 191、E 未选 3）。现行基线 `main @b1f1886`（864 动作）增量结论见 `tweakbyjie` `docs/reference/XOS-PLAYBOOK-INVENTORY.md` 0.2–0.5 节。

## 清单与看门的协作契约（重要）

用户裁定：**看门只核查，不自动改文件**。

- 人工清单：`docs/reference/XOS-PLAYBOOK-INVENTORY.md`；
- 指纹基线：`tools/xos-playbook-inventory.json`（每条动作 type/key/fingerprint/行号 + review_state + 上游文件 sha256）；
- 核查脚本 `tools/check-xos-inventory.ps1`：默认只读，输出 added/removed/changed 到 `xos-inventory-check.md`，退出码 0=一致、10=需更新、20=异常；`-Apply` 只在人工显式执行时写文档与基线；
- `upstream-watch.yml` 保持 `contents: read`，把核查结论贴进 issue；**绝不自动提交、不自动推进 `upstream-sources.json` 基线**——评估门槛由人把守。

## 踩过的坑

1. **先核分支现状再定基线**：XOS 早期活体在 `dev`，2026-12-21 后 `dev` 已删并迁回 `main`，每次评估前先查 `gh api repos/<r>/branches`。
2. **上游 `main` 发生历史重写时用 tree SHA 核验真实增量**：2026-12-28 `compare 0ccf829...main` 返回 `404 No common ancestor`，经 `gh api repos/imribiy/XOS/commits/<sha> --jq '.commit.tree.sha'` 确认旧 `06c3d10` ≡ 新 `v1.1.10`（`0b6d19f`）、旧 `0ccf829` ≡ 新 `bc389f9`，再以新 tag `compare/v1.1.10...main` 获取真实文件差异。
3. **运行 `tools/check-xos-inventory.ps1` 须用 `pwsh -NoProfile -File`**：以 `pwsh -NoProfile -Command "& '.../check-xos-inventory.ps1'"` 调用会报 `Join-PosixPath` 未识别（exit 1）；改用 `-File`（与 CI 一致）正常。
4. **手工推进 `reviewed_head`/`reviewed_at` 后 `-Apply` 需跑两遍**：`Test-XosInventory` 先用旧 `manifest.actions` 对比上游并生成 delta 区块，再写回新基线，故首轮 `-Apply` 退出码 10 并写出旧→新变更表（同时刷新 `actions`/`last_seen_head`），次轮 `-Apply` 退出码 0 才会将文档区块刷成 `0 / 0 / 0` 且保持 `generated_at` 幂等。
5. **playbook 的 YAML 是 AME Wizard 私有标签**（`!registryValue` / `!task` 等），解析要按行/块处理并递归展开 `!task`；PowerShell 侧手写解析器需覆盖 flow map、块标量（`command: >-`）与引号风格。
6. **多行块行号会漂**：文档里 `custom.yml:行号` 指动作起始行，块内引用按值名检索核对；抽样发现过 7 处偏差，交付前要抽查。
7. **上游存在自相矛盾**：同一 playbook 里 `bam` 先置 4 又改回 3；`acpiex` 这类 Boot 级 ACPI 驱动被置 `Start=4`，照抄会直接开不了机——任何"全盘吸收"都不可接受。
8. 公开仓库里的清单文档要清掉本机绝对路径（改成「本仓库」或占位符）。
9. **tag 发版前先对齐 `tools/knowledge.lock.json`**：`tweakbyjie` 的 `ci.yml` 在 `refs/tags/v*` 时会校验 `knowledge.lock.json` 是否等于 `3304711297/youshouldknow` 最新 `main` SHA（`v0.5.1` 已对齐 `9e971d4133679afc2cdaf69a086bec07547ddc5e`），且 `tweakbyjie.ps1` 为 UTF-8 BOM + CRLF、`knowledge.lock.json` 为无 BOM + LF。
