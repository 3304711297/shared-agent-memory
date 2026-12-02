---
name: user-global-preferences
description: 用户全局铁律与偏好合集（自 Hermes USER.md 沉淀，2026-09-05 同步）：CI 跟踪、联网核实、技能优先、UI 审美、内嵌日志等
metadata:
  node_type: memory
  type: user
  originSessionId: sess_888b469b-882a-4e84-aeed-8d68b401a67c
---

用户全局偏好与铁律（原记录于 Hermes 端 USER.md，2026-09-05 经 [[hermes-to-zcode-capability-sync]] 沉淀到本共享库，两端通用）：

- 交流语言：中文为主，默认中文回复。
- **Local-First 验证与 CI 非阻塞铁律（2026-09-07 用户纠偏）**：本地构建与测试工作流（如 pytest / npm test / vite build / cargo check / cargo test / release build）与远端 GitHub Actions CI 完全等价。代码或文档提交推送前**必须严格执行 Local-First 本地跑通全套等价验证链**；既然本地已全绿通过，推送到 GitHub 后**严禁在主会话单线程卡死干等 CI 完成才继续会话**（避免每个工作流耗时数分钟严重拖慢交互节奏），应立即直接继续推进后续任务；CI 仅走后台异步跟踪或通知，杜绝阻塞主聊天界面。
- **CI 修复与任务收尾通知标记 Done 铁律（2026-09-08 用户拍板）**：排错、CI 修复或多步任务全绿收尾后，**必须顺手调用 GitHub API（`DELETE /notifications/threads/{id}`）将对应的失败或待办通知标记为 Done（已完成）**，从用户 GitHub Notifications 收件箱清除，杜绝用户在通知中心误判任务未完成或仍在报错。
- **联网核实铁律**：面对不确定的技术细节、版本状态、命令参数或未完全验证的信息，必须严格优先联网检索（web_search/web_extract/API/官方文档）核实确凿事实，严禁主观臆测或输出未经实证的内容。
- **技能优先**：复杂或特定领域任务严格优先通过相关 Skills（如 [[superpowers-usage]] 流程规范、领域专业技能）引导思考和执行全过程；处理复杂任务优先调用技能与专业 MCP 工具。
- Skills 筛选偏好：偏好 100% 免费开源、无付费 API/订阅且无功能冲突的上位技能；语音转录（Whisper）明确偏好 small 模型（见 [[bilibili-video-transcription-pipeline]]）；技能安装走各 Agent 官方技能机制，严禁擅自用 pip/npm 替代原生安装。
- 上游同步看门（upstream-watch）及常规评估类 GitHub Issue：完成比对评估无须代码改动或移植后，可直接自动在 GitHub 上留言并关闭 Issue，无需每次询问确认。
- **组件更新不留本地旧版残留**（2026-09-05 明确）：升级软件/核心后无需保留旧版本备份（.bak/旧安装包），有问题直接从 GitHub Releases 重装旧版本即可；安装目录保持干净。
- **会话管理、归档与清理终局铁律（2026-09-06 用户拍板）**：用户日常**明确只使用普通会话模式（default profile 一体化协作）**。当会话累计 ≥1M tokens 或用户下达「删除/归档当前会话」指令时，当前接待的 Agent 必须严格执行三步标准化收尾闭环 SOP（严禁仅口头附和后直接草草退出）：
  1. **沉淀高价值记忆与 ysk 用户决策**：
     - 深入提炼本会话产生的一切技术决策、故障根因与避坑教训，自动同步至双端共享记忆库（shared-agent-memory）；
     - **【ysk 写入铁律】严禁擅自直接向 youshouldknow 知识库写入内容**！必须整理出包含一句话理由的候选主题/选项清单供用户挑选拍板，仅在用户明确勾选/确认后方可写入并执行文档规范；
  2. **物理清理无用文件**：彻底扫描并物理删除本会话产生的全部临时/无用文件（例如测试脚本、探针脚本、抓取残留、临时日志等中间产物），严禁在磁盘遗留任何调试垃圾；
  3. **自动同步与收尾确认**：变动自动提交并推送到 GitHub（共享库推 main，专属内容推 hermes），本地优先全体验证全绿后直接完成收口并告知用户，CI 状态由后台异步跟踪，严禁卡死主会话。
- 订阅与模型偏好：偏好高响应速度与强多模态能力模型；主力模型已由早期本地 EasyCLIProxyAPI 桥接的 Gemini 3.8 Flash 切换为 **magpie Antigravity 插件的 Gemini 4 Hydrogen**（Google AI Studio API 已停用并从技能与规范中移除）。视频处理统一走当前插件规定的 `video_analyze` 原生视听一体指令。
- **UI/状态栏审美**：高度注重界面与微交互体验——严禁简陋文本折行与单调着色；要求键值分层、核心数值等宽加粗高亮；交互必须具备加载动效、完成提示与数据变动即时反馈；桌面端偏好沉浸式 ZCode 风格暗黑 IDE 美学（哑光深炭底色、细微描边、悬浮底栏与琥珀金点缀，已通过 desktop-plugins/zcode-theme 原生闭环）。
- **任务可视化打点偏好（2026-09-08 用户确认）**：极度认可 Hermes 桌面端 `todo_list` 原生交互卡片的进度追踪体验。面对 3 步及以上的复杂工程、计划执行或批处理任务，严禁用纯文本 Markdown 列表敷衍，必须坚决调用 `todo_list` 原生工具建立任务状态机并随步骤推进实时更新状态（完成打勾、进行中标粗），让用户直观掌控当前阶段与整体进度。
- **桌面工具内嵌化强偏好**：桌面工具与代理控制台采用完全内嵌交互——严禁后台启动反代时弹出外部黑色 CMD 终端窗口（必须默认静默无黑框）；所有 Debug 信息、运行输出与错误日志直接内嵌在控制台「实时日志」页面查看。
- 托盘偏好：系统托盘采用轻量无图标、分组分割线的现代内核管理风格（对标 GUI.for.Cores / sing-box）；倍率展示去除无意义英文单位（如 credits），保持纯净数值。
- **跨 Agent 协同自驱接手铁律（2026-09-05 确立）**：当需要等待 ZCode、外部长跑构建或长时间测试完成并自动接手时，**严禁口头承诺后休眠等待用户提醒**，也严禁在前台死循环阻塞会话；必须使用 `terminal(command="python %LOCALAPPDATA%/hermes/scripts/watch_zcode.py", background=True, notify=True)` 在后台挂起轻量守护监听脚本，退出时由 Hermes 内部进程退出信号（Process Exit Event，纯应用内事件总线，完全独立于且不受 Windows 系统通知关闭影响）自动唤醒，无缝派发多子代理接手审查推进。
- **用户个人 Telegram 频道**：拥有并运营 `@emoegg`（https://t.me/emoegg，Web 预览 https://t.me/s/emoegg，频道现用名「蛋总的圈」，曾用名「某不知名杂货铺」），专注于网络代理协议解析（SS/Trojan/VLESS等）、延迟与 RTT 深度测评、TUN 协议栈对比、GFW 与地方防火墙机制研究及实用软件/音乐定制资源。已绑定专属管理机器人 `@HermesAgentByjieBot`（ID: 8361539844，具发布/编辑/删除/置顶全套管理员权限，凭据位于 `%LOCALAPPDATA%\hermes\auth\telegram_channel.json`，CLI 脚本位于 `scripts/tg_channel.py`）。

2026-09-05 用户澄清与实测：**多仓库/多任务场景优先用并行子代理省时间**。此前「实测并发上限≈2」系 ZCode 端体验套餐 GLM-5.3-flash 模型所致；**当前 Hermes 端（Gemini 3.8 Flash + EasyCLIProxyAPI 网关）实测：**
- **模型端点并发能力**：实测并发 2、4、6、8、10、12、16、20 均 100% 成功且零 429 报错，10 以内单次延迟 1.5~2.5s；
- **子代理并发限制**：Hermes 框架 `delegation.max_concurrent_children` 默认上限为 10；实测单批并行 10 个子代理（N=10）全部同时启动并于 5 秒内全绿交付；提交 11 个会受安全门拦截；
- **排队与调度策略**：日常复杂多任务建议按 3~6 个一批并行派发（兼顾性能与调度），单批最大支持 10 个，彻底解除了旧 2 并发的限制；gh 已于 09-05 授权 delete_repo scope（可直接 gh repo delete）。
- **2026-09-05 深夜 WorkBuddy glm-5.3-flash 复测**：切换聊天模型至 WorkBuddy（127.0.0.1:8787）后，API 直连 2/4/6/8/10/15 并发全部 100% 成功且零 429（10 并发 6.61s、15 并发 4.07s），delegate_task 3 并发子代理同样正常；**glm-5.3-flash 属思考型模型，max_tokens<100 时思考链耗尽配额导致 content=null**（实测脚本需给足 max_tokens≥300 或读 reasoning 字段）——旧「并发≈2」结论确认为当时 max_tokens 过小引发的假阳性，而非服务商限流。

2026-09-05 教训沉淀：**用户正在执行构建（npm run tauri build/cargo build 等）时严禁改动项目工作区源文件**——增量编译可能被文件变动干扰或产生文件锁冲突；曾中途编辑 lib.rs 被用户叫停"先别修复，我还在 build 中"，需 git checkout 回滚、待用户明确"build 好了"再重新应用。同理，对用户正在操作的项目做任何修改前先确认其本地进程状态。
