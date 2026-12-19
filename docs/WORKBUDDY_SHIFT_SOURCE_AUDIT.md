# WorkBuddy Shift 主线代码审计

审计日期：2026-12-19

## 1. 审计基准

- 上游仓库：[magicapple123/workbuddy-shift](https://github.com/magicapple123/workbuddy-shift)
- 审计 HEAD：`8965f97f41f191f0d7a8f70388452fe789682ac9`
- HEAD 提交：`feat(ISS-03): 支持 WorkBuddy 国际版每日签到（独立自动开关默认关、进度展示）`
- 上游根 Cargo workspace 版本：`0.10.8`
- 许可证：MIT；已核对上游 `LICENSE` 与 `NOTICE`。
- 上游派生关系：WorkBuddy Shift 基于 `changexbc/workbuddy-switch`，NOTICE 明确保留原项目版权与 MIT 声明；另有 companion 三件套及 companion-ui 的独立来源/许可证声明。

本文件描述的是上述固定提交的代码事实。继续集成前必须重新确认上游 HEAD，并固定到明确 SHA，不得使用浮动的默认分支作为可复现构建基线。

## 2. 实际工程结构

上游不是一个简单 Tauri UI 项目，而是六个 Rust crate + 两个前端工程：

| 层 | 路径 | 职责 |
| --- | --- | --- |
| 业务核心 | `crates/wb-shift-core` | 账号、切换、会话、签到、刷新、统计等；不依赖 Tauri/Axum |
| 本地 HTTP / CLI | `crates/wb-shift-server` | Axum API、WebUI 服务与 CLI |
| 桌面宿主 | `src-tauri` | Tauri 2 commands、托盘、更新、单实例及窗口装配 |
| 悬浮窗核心 | `crates/companion-core` | 客户端 hook 与会话监控状态归一化 |
| 悬浮窗运行时 | `crates/companion-runtime` | 本地监控服务与 hook 客户端 |
| 悬浮窗桌面插件 | `crates/companion-desktop` | Tauri 插件、悬浮栏与设置窗口 |
| 主界面 | `src/` | React + TypeScript 前端 |
| 悬浮窗界面 | `companion-ui/` | 独立前端工程 |

根 `Cargo.toml` 固定六个 workspace 成员；根 `package.json` 使用 pnpm workspace，并将 `companion-ui` 纳入工作区。不能只复制 `src/` 或只复制 `src-tauri/`，否则会缺失业务 crate、server、companion、构建脚本和契约门禁。

## 3. 已核验的关键实现

### 3.1 账号切换与凭据所有权

- `crates/wb-shift-core/src/modules/switch/execute.rs` 是切换生命周期编排入口。
- `crates/wb-shift-core/src/modules/credential_owner/handoff.rs` 实现切走/切回的客户端登录态快照交接。
- 快照原样保存官方认证文件的 `account` 与 `auth` JSON 子树，不解密、不重放、不自行生成 refresh token。
- 恢复前校验 UID、refresh token 剩余有效期、客户端登出标记及加密信封 keyId；校验失败必须回退 OAuth，不能强行写入。
- `credential_owner/store.rs` 将设备角色、账号凭据所有权、刷新 inflight 记录与审计事件分开保存，并采用 fail-closed 读取语义。
- `auth_file/sync.rs` 的凭据锁与刷新写回互斥，锁顺序是安全契约，不应在移植时简化。

### 3.2 会话复制、关联与同步

- 核心入口：`crates/wb-shift-core/src/modules/session_link.rs`。
- 存储由关联组主表、配对基线、操作日志、一次性预览凭据构成。
- 同步判定使用规范化 JSONL 行摘要与内容摘要；支持有序前缀快进、分叉识别、预览后写入与操作恢复。
- 写入由跨进程锁、原子写、预分配目标 UUID、操作阶段日志保护。
- 前端动作编排在 `src/pages/sessions/hooks/use-session-actions.ts`，页面不直接承担数据层写入规则。
- 这套模块是 BuddyPool 会话复制/同步功能的首选实现来源，不应再平行开发一套 Python JSONL parser/sync engine。

### 3.3 双宿主契约

上游同一份 core 被 Tauri 桌面宿主与 Axum HTTP 宿主复用。新增能力要同步 core、Tauri command、Axum handler、前端 ROUTES/types，并通过仓库脚本校验。BuddyPool 若保留桌面 + WebUI，也应沿用这个结构，避免两端业务规则分叉。

## 4. 许可证与署名要求

上游根许可证为 MIT。复制或实质性改编上游代码时，必须保留 MIT 许可证文本及版权声明，并遵守 `NOTICE` 对 workbuddy-switch 和 companion/agent-companion 来源的归属说明。被复制的第三方依赖仍需保留各自许可证。

BuddyPool 应新增自己的产品声明，但不得删除或覆盖上游版权归属。不能因为产品改名就批量替换 Tauri identifier、crate/package 名、数据目录、命令名、窗口 label、事件名或 localStorage key；这些都是兼容契约，需要单独制定迁移与回滚方案。

## 5. 对 BuddyPool 现有代码的影响

BuddyPool 当前的 Python `sync_engine.py`、`local_adapter.py`、`inspection_cli.py`、`jsonl_shape.py` 是独立诊断/原型代码，不是 Shift 的生产实现，也不能替代 Shift 的账号凭据交接、SQLite 备份、会话关联基线和跨进程锁。

处理原则：

1. 在确定整体导入方式前保留现有 Python 文件，不直接删除。
2. 不再扩展 Python 侧的 WorkBuddy 数据格式推断与生产会话同步。
3. 后续以 Shift 的 Rust core 和现有测试为权威实现；Python 工具仅在确有独立诊断价值时保留。
4. 任何迁移都先加兼容测试和数据备份，不触碰用户真实 WorkBuddy 数据目录做开发测试。

## 6. 推荐整合路线

### 阶段 A：固定上游与构建基线

1. 固定上述上游 SHA（或在再次核验后更新为新的 SHA）。
2. 将上游完整工程作为 BuddyPool 的基线，而不是零散摘取单个模块。
3. 保留上游六 crate、两个前端工程、脚本、CI、LICENSE、NOTICE、测试夹具和架构文档。
4. 在隔离的临时数据目录执行依赖安装、Rust 测试、前端测试和构建；禁止连接真实账号做自动化写操作。

### 阶段 B：产品化改名

1. 将用户可见产品名称改为 WorkBuddy Pool。
2. 明确保留与上游兼容的存储/协议标识，直到迁移器、双读/回滚和升级测试齐备。
3. 对产品标识与运行时标识分开处理；不做全局字符串替换。
4. 更新 README、设置/关于页面、安装包元数据与发布流程，同时保留 NOTICE。

### 阶段 C：BuddyPool 专属功能

在 Shift 已有能力上做增量扩展：账号池/账号分组、会话跨账号/跨设备迁移、同步状态和冲突处理、积分与 Token 汇总视图、可审计的备份恢复。已有能力不重写；缺口先以 issue 和测试定义，再在 core 层补齐。

## 7. 当前结论

**WorkBuddy Shift 是 BuddyPool 的主代码基线。** 最稳妥的路线是完整继承其仓库结构后再做产品化改造，而不是把 Shift 当作若干代码片段来源。

本次只完成源代码结构与关键模块的静态审计，尚未在本地克隆构建，也未执行上游测试。没有声称构建或 CI 已通过。下一步应确定完整导入/派生仓库策略，并在隔离环境建立基线构建。
