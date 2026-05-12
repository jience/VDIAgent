# VDIAgent i18n 多语言支持设计文档 (Phase 7.2)

**日期:** 2026-04-10
**状态:** 已批准 (Approved)
**目标:** 实现全系统单一语言切换支持 (zh_CN, en_US)，涵盖 Backend Agent、IM Adapters 和 Web UI。

---

## 1. 核心架构设计

采用 **集中式统一管理 (Centralized i18n)** 模式。所有的翻译字符串统一定义在后端的 `i18n.py` 中，其他组件通过工具函数或 API 获取。

### 1.1 环境变量驱动
通过 `.env` 中的 `DEFAULT_LANGUAGE` 决定全局语言：
- `DEFAULT_LANGUAGE=zh_CN` (默认)
- `DEFAULT_LANGUAGE=en_US`

---

## 2. 翻译字典结构 (`src/vdiagent/i18n.py`)

建立一个双层字典结构，包含以下核心 Key：

| Key | 说明 |
| :--- | :--- |
| `agent_system_prompt` | 注入 LLM 的语言强制指令 |
| `im_alert_title` | IM 告警卡片的主标题 |
| `im_approval_title` | IM 审批卡片的主标题 |
| `im_btn_approve` | 审批按钮：同意 |
| `im_btn_reject` | 审批按钮：拒绝 |
| `web_placeholder` | Web UI 输入框占位符 |
| `web_connecting` | Web UI 连接状态文本 |
| `report_title` | 系统检查报告标题 |
| `report_metrics` | 报告中的各项指标名称 (CPU, MEM, etc.) |

---

## 3. 组件集成方案

### 3.1 后端 Agent (`agent.py`)
- 在 `VDI_SYSTEM_PROMPT` 中动态追加：`"Respond in [Language Name]."`
- 从 `i18n.py` 获取对应的 `agent_system_prompt` 文本。

### 3.2 IM 适配器 (`adapters/`)
- 修改 `WeComAdapter`, `DingTalkAdapter`, `LarkAdapter` 中的硬编码字符串。
- 示例：`title = get_i18n_text("im_alert_title")`

### 3.3 系统工具 (`tools.py`)
- `inspect_system` 函数生成的 Markdown 报表将使用 `get_i18n_text` 动态生成。

### 3.4 Web UI 前端
- **后端 API**: 新增 `GET /api/v1/i18n` 接口，返回当前语言的所有 UI 翻译字典。
- **前端加载**: 在 `App.tsx` 初始化阶段调用该接口，将结果存入 `I18nContext`。
- **UI 渲染**: 使用 `useI18n` hook 替换所有硬编码的 English 字符串。

---

## 4. 实施路线图 (Next Steps)

1.  **基础建设**: 创建 `i18n.py` 并实现 `get_i18n_text` 工具函数。
2.  **后端重构**: 替换 `agent.py`, `tools.py` 和各 IM 适配器中的硬编码文本。
3.  **API 扩展**: 在 `server.py` 中新增 i18n 接口。
4.  **前端改造**: 在 Web UI 中集成 `I18nContext` 并替换 UI 文字。
5.  **验证**: 通过切换环境变量测试 zh_CN 和 en_US 的全流程表现。

---

## 5. 风险与考量
- **LLM 语言漂移**: 即使有 System Prompt，LLM 偶尔也可能回复错语言。**对策**: 在提示词中强调 "Strictly use [Language]"。
- **静态资源更新**: 切换语言后需要重启 Docker 容器（除非实现热加载）。**对策**: 在 `DEPLOY.md` 中注明切换语言需重启。
