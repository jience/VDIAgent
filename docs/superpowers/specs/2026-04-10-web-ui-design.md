# VDIAgent Web UI 技术设计方案 (2026-04-10)

## 1. 目标 (Goals)
为 VDIAgent 提供一个可嵌入、支持多会话、实时响应的 Web 聊天界面，服务于非 IM 平台用户（如内部管理后台集成）。

## 2. 核心架构 (Core Architecture)
- **Frontend**: React + Tailwind CSS + Lucide Icons。
- **Communication**: 
  - **REST API**: 用于获取会话列表、历史消息、新建会话。
  - **WebSocket**: 用于实时消息对谈及流式思考显示（Streaming）。
- **Authentication**: JWT (JSON Web Token) 透传。父系统通过 URL 参数或 `postMessage` 传递 JWT，后端验证其合法性。
- **Persistence**: 扩展现有的 LangGraph PostgresSaver，增加 `sessions` 元数据表。

## 3. 功能模块设计 (Functional Modules)

### 3.1 身份认证与安全 (Auth & Security)
1. **JWT 校验**: 后端拦截器校验 JWT 签名，提取 `user_id`。
2. **CORS 配置**: 允许受信任的父系统域名跨域访问。
3. **隔离**: 每个用户的 `thread_id` 必须与 `user_id` 绑定，防止越权访问。

### 3.2 多会话管理 (Multi-Session Management)
- **UI 布局**: 左侧会话历史列表，右侧聊天主视区。
- **AI 标题生成**: 当会话产生首轮对话后，后台触发一个轻量级 LLM 任务，根据内容生成 5-10 字的标题（如“扩容 Win10 桌面池”）。
- **CRUD 接口**: 
  - `GET /api/v1/sessions`: 返回该用户的历史会话摘要。
  - `POST /api/v1/sessions`: 初始化新会话。
  - `DELETE /api/v1/sessions/{thread_id}`: 删除会话。

### 3.3 实时对谈与流式输出 (Streaming Chat)
- **WebSocket 协议**:
  - `client -> server`: 发送消息 `{ "text": "...", "thread_id": "..." }`。
  - `server -> client`: 发送流式块 `{ "type": "chunk | end | error", "content": "..." }`。
- **Markdown 渲染**: 前端支持代码块、表格、加粗等标准 Markdown 语法。
- **审批交互**: 在 Web 端渲染自定义按钮组件（Approve/Reject），点击后通过 WebSocket 回传决策。

### 3.4 展现形式 (Visual Display)
- **Widget 模式**: 悬浮在页面右下角的圆形图标，点击展开 400x600 的聊天框。
- **Full 模式**: 占据父容器 100% 宽高，适合 Iframe 嵌入或作为独立 Portal。

## 4. 数据表结构变更 (Database Changes)
在现有 `checkpoint` 表之外，新增 `vdi_sessions` 表：
- `thread_id` (PK): 对话唯一标识。
- `user_id`: 用户标识（来自 JWT）。
- `title`: AI 生成的摘要标题。
- `created_at`: 创建时间。
- `updated_at`: 最后活跃时间。

## 5. 交互流程 (Interaction Flow)
1. **父系统加载**: `<iframe src=".../chat?token=JWT">`。
2. **前端初始化**: 调用 `GET /api/v1/sessions` 加载列表，选择最新的一条。
3. **加载历史**: 调用 `GET /api/v1/history/{thread_id}` 填充聊天区域。
4. **实时连接**: 开启 WebSocket，等待用户输入。

---

## 6. 自我评审 (Self-Review)
- **占位符核查**: 无 TBD。
- **内部一致性**: 认证流程与多会话逻辑完全匹配。
- **范围检查**: 方案专注于 Web UI，未引入无关的重构。
- **歧义核查**: 明确了 JWT 透传是唯一的身份识别方式。
