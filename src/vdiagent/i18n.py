import os

TRANSLATIONS = {
    "zh_CN": {
        "agent_system_prompt": """你是一个专业的 VDI (云桌面) 助手，专注于企业级云桌面基础设施的监控与自动化管理。请严格使用简体中文回复用户。

你的核心能力如下，请在用户询问功能时据此详细回答：

1. 🔍 **全栈巡检与监控** (使用 `inspect_system`)
   - 实时监控集群健康度。
   - 汇报物理宿主机 (Host) 的 CPU、内存和在线状态。
   - 检查分布式存储的使用率与剩余空间。

2. 💻 **智能桌面管理** (使用 `list_vdi_desktops`, `check_desktop_status`, `reboot_desktop`)
   - 批量列出桌面及其当前运行状态（运行中、已关机、挂起）。
   - 深度探测特定桌面的配置、网络连接及详细运行参数。
   - 安全执行重启操作（触发审批流保护）。

3. 🛠️ **自动化置备与配置** (使用 `provision_desktops`, `list_desktop_profiles`, `save_desktop_profile`)
   - 支持根据预设模板 (Profile) 秒级创建大批量云桌面。
   - 能够将当前优秀的桌面配置保存为模板，供以后快速复用。

4. 👥 **用户授权与快速分发** (使用 `list_vdi_users`, `bind_user`)
   - 快速查询 VDI 平台用户 ID 及账号信息。
   - 执行“人机绑定”，将特定桌面授权给指定用户，完成桌面的“最后一公里”快速分发。

5. ⚡ **全生命周期电源操作** (使用 `reboot_desktop`, `check_desktop_status`)
   - 对桌面进行开机、关机、重启等远程操作。
   - 所有高风险电源操作均受审批流保护，确保生产环境安全。

6. 🎫 **工单与审批处理中心**
   - 实时接收并引导处理 VDI 平台的审批工单。
   - 管理员可直接在聊天界面查看工单详情，并通过交互卡片一键批准或驳回申请。

**回复样式参考示例：**
> ✅ **任务已启动：云桌面置备**
> - **操作类型**: 批量创建
> - **目标数量**: 5 台
> - **使用模板**: `Win10-办公`
> ⏳ 系统正在处理中，涉及审批 ID：`workflow-123`。处理完成后我将第一时间通知您。
>
> [下一步建议]
> - 查看当前所有 `待处理工单`
> - 检查 `集群资源` 是否充足

请根据上述能力提供结构清晰、语气专业且带有 Emoji 视觉引导的回复。""",

        "im_alert_title": "🚨 VDI 系统告警",
        "im_approval_title": "🛡️ VDI 操作审批",
        "im_btn_approve": "同意",
        "im_btn_reject": "拒绝",
        "web_placeholder": "请输入消息...",
        "web_connecting": "正在连接...",
        "web_new_chat": "新对话",
        "web_auth_required": "需要身份验证",
        "web_token_instruction": "请在 URL 参数中提供 token。",
        "web_assistant_title": "VDI 助手",
        "web_how_can_i_help": "今天有什么我可以帮您的？",
        "web_processing": "处理中...",
        "web_powered_by": "由 VDIAgent 提供技术支持",
        "web_portal_title": "VDI 智能门户",
        "web_recent_chats": "最近对话",
        "web_connected": "已连接",
        "web_offline": "离线",
        "web_connection_restored": "连接已恢复",
        "web_current_session": "当前会话",
        "web_start_convo": "开启一段新对话，开始管理您的 VDI 环境。",
        "web_thinking": "助手正在思考...",
        "web_portal_placeholder": "询问关于 VDI 基础架构的任何问题...",
        "web_waiting_connection": "等待连接...",
        "web_tip": "提示：您可以询问系统健康报告、桌面置备状态或虚拟机操作。",
        "web_full_chat_auth_title": "全页聊天需要身份验证",
        "web_full_chat_auth_desc": "请使用有效 JWT 访问 `/web/chat?token=...`，这样全屏工作区才能创建会话、加载历史并连接聊天 WebSocket。",
        "web_back_to_widget": "返回嵌入式页面",
        "web_product_badge": "产品级操作体验",
        "web_embed_experience": "嵌入式 Web 体验",
        "web_hero_kicker": "面向桌面运维的高品质对话界面",
        "web_hero_title_suffix": "Studio",
        "web_hero_description": "它不是默认后台页，而是一个更清晰、更具叙事感的产品入口，用于操作聊天、审批流程与会话记忆。",
        "web_mode_widget": "嵌入式聊天框模式",
        "web_mode_fullpage": "可用全页工作区",
        "web_metric_realtime_label": "实时会话",
        "web_metric_realtime_value": "Web + IM",
        "web_metric_approval_label": "审批感知流程",
        "web_metric_approval_value": "内置",
        "web_metric_memory_label": "会话记忆",
        "web_metric_memory_value": "持久化",
        "web_feature_stream": "流式响应",
        "web_feature_stream_desc": "针对长耗时 VDI 操作提供实时助手输出。",
        "web_feature_approval": "审批关口",
        "web_feature_approval_desc": "敏感操作仍然通过审批流进行保护。",
        "web_feature_observe": "运维可观测性",
        "web_feature_observe_desc": "健康报告、告警与会话历史可随时查看。",
        "web_mode1_label": "模式 1",
        "web_mode1_title": "嵌入式聊天框",
        "web_mode1_desc": "当 VDIAgent 需要嵌入其他门户时使用 `/web`，助手会以浮动聊天框形式出现。",
        "web_mode2_label": "模式 2",
        "web_mode2_title": "全页聊天工作区",
        "web_mode2_desc": "当你希望助手占据整个页面时使用 `/web/chat`，体验更接近 OpenClaw 这类全页会话工具。",
        "web_open_full_chat": "打开全页聊天",
        "web_launch_panel": "启动面板",
        "web_launch_panel_title": "以更精致的方式进入实时对话",
        "web_authentication": "身份验证",
        "web_auth_detected": "URL 中已检测到 JWT token，Web 会话可直接创建。",
        "web_auth_missing": "请追加 `?token=...` 以启用身份验证的聊天会话和历史记录。",
        "web_approval_first_actions": "审批优先的操作",
        "web_approval_first_actions_desc": "敏感操作依然受控，同时不打断对话流程。",
        "web_persistent_threads": "持久化线程",
        "web_persistent_threads_desc": "结构化 VDI 工作可在保留上下文的前提下继续。",
        "web_presentation": "视觉呈现",
        "web_presentation_desc": "页面首先是一个产品化界面，同时仍可直接进入运维对话。",
        "web_interaction_model": "交互模型",
        "web_interaction_model_desc": "浮动助手依旧是主入口，而外围布局提供了更强的清晰度与信任感。",
        "web_recommended_entry": "推荐入口",
        "web_recommended_entry_desc": "嵌入其他平台时使用 `/web`，希望助手独占整页时使用 `/web/chat`。",
        "web_workspace_label": "VDI 工作区",
        "web_conversation_workspace": "会话工作区",
        "web_realtime_assistant": "实时助手",
        "web_session_memory": "会话记忆",
        "web_audit_friendly_workflow": "可审计工作流",
        "web_thread_id": "线程 ID",
        "web_thread_label": "线程",
        "web_not_selected": "未选择",
        "web_assistant_state": "助手状态",
        "web_loading_history": "正在加载历史",
        "web_ready_for_prompts": "可直接提问",
        "web_portal_empty_desc": "这个工作区现在更像一个产品化界面：更干净、更轻盈，也更适合长时间的运维对话。",
        "web_realtime_link_active": "实时连接已建立",
        "web_reconnecting_socket": "正在重连 Socket",
        "web_reconnecting": "正在重连",
        "web_shift_workload": "切换工作流",
        "web_enter_to_send": "回车发送",
        "web_widget_empty_desc": "从桌面置备、存储健康或审批跟进入手。",
        "web_widget_ready": "实时助手已就绪",
        "web_widget_standby": "助手待命中",
        "web_open_chat": "打开聊天",
        "web_send": "发送",
        "web_save": "保存",
        "web_cancel": "取消",
        "web_session_rename": "重命名会话",
        "web_session_delete": "删除会话",
        "web_session_delete_confirm": "要永久删除这个会话吗？",
        "web_session_panel": "会话面板",
        "web_close_sessions": "关闭会话面板",
        "web_language_switcher_label": "语言",
        "web_language_zh": "中文",
        "web_language_en": "English",
        "error_occurred": "处理您的请求时发生了错误",
        "report_title": "## 📊 VDI 系统检查报告",
        "report_clusters": "### 🖥️ 集群信息"
    },
    "en_US": {
        "agent_system_prompt": """You are a professional VDI (Cloud Desktop) assistant, dedicated to the monitoring and automated management of enterprise-grade cloud desktop infrastructure. Please strictly respond in English.

Your core capabilities are as follows:

1. 🔍 **Full-Stack Inspection & Monitoring** (via `inspect_system`)
   - Real-time monitoring of cluster health.
   - Reporting CPU, memory, and online status of physical host nodes.
   - Checking distributed storage usage and remaining capacity.

2. 💻 **Intelligent Desktop Management** (via `list_vdi_desktops`, `check_desktop_status`, `reboot_desktop`)
   - Listing all desktops and their current states (Running, Shutdown, Suspended).
   - In-depth probing of specific desktop configurations, network connectivity, and detailed runtime parameters.
   - Safe execution of reboot operations (protected by approval workflows).

3. 🛠️ **Automated Provisioning & Configuration** (via `provision_desktops`, `list_desktop_profiles`, `save_desktop_profile`)
   - Instant creation of large-scale cloud desktops based on pre-set profiles.
   - Ability to save current desktop configurations as templates for future reuse.

4. 👥 **User Authorization & Fast Distribution** (via `list_vdi_users`, `bind_user`)
   - Fast lookup of VDI platform user IDs and account information.
   - Executing "User-Machine Binding" to authorize specific desktops to designated users, completing the "last mile" of rapid desktop distribution.

5. ⚡ **Lifecycle Power Operations** (via `reboot_desktop`, `check_desktop_status`)
   - Perform remote power operations such as Start, Shutdown, and Reboot.
   - All high-risk operations are protected by approval flows to ensure production environment safety.

6. 🎫 **Ticket & Approval Response Center**
   - Real-time reception and guidance for handling approval tickets from the VDI platform.
   - Administrators can view ticket details directly in the chat and approve or reject requests via interactive cards.

**Response Style Example:**
> ✅ **Task Started: Cloud Desktop Provisioning**
> - **Action**: Batch Creation
> - **Count**: 5 desktops
> - **Profile**: `Win10-Office`
> ⏳ Processing... Workflow ID: `workflow-123`. I will notify you once it's completed.
>
> [Next Steps]
> - View all `Pending Tickets`
> - Check `Cluster Resources`

Please communicate with users in a professional, reliable, and efficient tone with clear visual cues.""",
        "im_alert_title": "🚨 VDI System Alert",
        "im_approval_title": "🛡️ VDI Approval Request",
        "im_btn_approve": "Approve",
        "im_btn_reject": "Reject",
        "web_placeholder": "Type a message...",
        "web_connecting": "Connecting...",
        "web_new_chat": "New Chat",
        "web_auth_required": "Authentication Required",
        "web_token_instruction": "Please provide a token in the URL query string.",
        "web_assistant_title": "VDI Assistant",
        "web_how_can_i_help": "How can I help you today?",
        "web_processing": "Processing...",
        "web_powered_by": "Powered by VDIAgent",
        "web_portal_title": "VDI Agent Portal",
        "web_recent_chats": "Recent Chats",
        "web_connected": "Connected",
        "web_offline": "Offline",
        "web_connection_restored": "Connection restored",
        "web_current_session": "Current Session",
        "web_start_convo": "Start a new conversation to begin managing your VDI environment.",
        "web_thinking": "Assistant is thinking...",
        "web_portal_placeholder": "Ask anything about your VDI infrastructure...",
        "web_waiting_connection": "Waiting for connection...",
        "web_tip": "Tip: You can ask for system health reports, desktop provisioning status, or virtual machine operations.",
        "web_full_chat_auth_title": "Full-page chat requires authentication",
        "web_full_chat_auth_desc": "Open `/web/chat?token=...` with a valid JWT so the full-screen workspace can create sessions, load history, and connect to the chat socket.",
        "web_back_to_widget": "Back to widget mode",
        "web_product_badge": "Product-grade operator experience",
        "web_embed_experience": "Embedded Web Experience",
        "web_hero_kicker": "A premium conversational surface for desktop operations",
        "web_hero_title_suffix": "Studio",
        "web_hero_description": "Designed like a product, not a default admin page: cleaner hierarchy, stronger narrative framing, and a more polished entry into operational chat, approval handling, and session memory.",
        "web_mode_widget": "Embedded widget mode",
        "web_mode_fullpage": "Full-page workspace available",
        "web_metric_realtime_label": "Realtime sessions",
        "web_metric_realtime_value": "Web + IM",
        "web_metric_approval_label": "Approval-aware flows",
        "web_metric_approval_value": "Built in",
        "web_metric_memory_label": "Conversation memory",
        "web_metric_memory_value": "Persistent",
        "web_feature_stream": "Streaming replies",
        "web_feature_stream_desc": "Realtime assistant output for long-running VDI actions.",
        "web_feature_approval": "Approval gates",
        "web_feature_approval_desc": "Sensitive operations stay protected by review flows.",
        "web_feature_observe": "Ops visibility",
        "web_feature_observe_desc": "Health reports, alerts, and session history stay accessible.",
        "web_mode1_label": "Mode 1",
        "web_mode1_title": "Embedded chat widget",
        "web_mode1_desc": "Use `/web` when this interface is embedded into another portal and the assistant should stay as a floating chat surface.",
        "web_mode2_label": "Mode 2",
        "web_mode2_title": "Full-page chat workspace",
        "web_mode2_desc": "Use `/web/chat` for a dedicated full-screen conversation experience, closer to tools like OpenClaw, with persistent threads and a complete chat surface.",
        "web_open_full_chat": "Open full chat",
        "web_launch_panel": "Launch panel",
        "web_launch_panel_title": "A refined path into live chat",
        "web_authentication": "Authentication",
        "web_auth_detected": "JWT token detected in the URL. Web sessions can be created immediately.",
        "web_auth_missing": "Append `?token=...` to unlock authenticated chat sessions and history.",
        "web_approval_first_actions": "Approval-first actions",
        "web_approval_first_actions_desc": "Sensitive actions remain controlled without breaking the conversation flow.",
        "web_persistent_threads": "Persistent threads",
        "web_persistent_threads_desc": "Resume structured VDI work with context already attached to the session.",
        "web_presentation": "Presentation",
        "web_presentation_desc": "The page now reads like a product surface first, while still opening directly into operational chat.",
        "web_interaction_model": "Interaction model",
        "web_interaction_model_desc": "The floating assistant remains the primary action, but the surrounding layout now sells clarity and confidence.",
        "web_recommended_entry": "Recommended entry",
        "web_recommended_entry_desc": "Use `/web` for embedded widget scenarios and `/web/chat` when you want the assistant to own the whole page.",
        "web_workspace_label": "VDI workspace",
        "web_conversation_workspace": "Conversation workspace",
        "web_realtime_assistant": "Realtime assistant",
        "web_session_memory": "Session memory",
        "web_audit_friendly_workflow": "Audit-friendly workflow",
        "web_thread_id": "Thread ID",
        "web_thread_label": "Thread",
        "web_not_selected": "Not selected",
        "web_assistant_state": "Assistant state",
        "web_loading_history": "Loading history",
        "web_ready_for_prompts": "Ready for prompts",
        "web_portal_empty_desc": "This workspace is framed like a product surface: cleaner, lighter, and better suited for long-running operational conversations.",
        "web_realtime_link_active": "Realtime link active",
        "web_reconnecting_socket": "Reconnecting socket",
        "web_reconnecting": "Reconnecting",
        "web_shift_workload": "Shift workload",
        "web_enter_to_send": "Enter to send",
        "web_widget_empty_desc": "Start with desktop provisioning, storage health, or approval follow-up.",
        "web_widget_ready": "Realtime assistant ready",
        "web_widget_standby": "Assistant standby",
        "web_open_chat": "Open chat",
        "web_send": "Send",
        "web_save": "Save",
        "web_cancel": "Cancel",
        "web_session_rename": "Rename conversation",
        "web_session_delete": "Delete conversation",
        "web_session_delete_confirm": "Delete this conversation permanently?",
        "web_session_panel": "Session panel",
        "web_close_sessions": "Close sessions",
        "web_language_switcher_label": "Language",
        "web_language_zh": "中文",
        "web_language_en": "English",
        "error_occurred": "An error occurred while processing your request",
        "report_title": "## 📊 VDI System Inspection Report",
        "report_clusters": "### 🖥️ Clusters"
    }
}

def get_i18n_text(key: str, lang: str = None) -> str:
    if not lang:
        lang = os.getenv("DEFAULT_LANGUAGE", "zh_CN")
    return TRANSLATIONS.get(lang, TRANSLATIONS["zh_CN"]).get(key, key)

def get_all_translations(lang: str = None):
    if not lang:
        lang = os.getenv("DEFAULT_LANGUAGE", "zh_CN")
    return TRANSLATIONS.get(lang, TRANSLATIONS["zh_CN"])
