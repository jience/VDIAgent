# Design Spec: VDIAgent - Unified IM Adapter Framework

**Date:** 2026-04-01
**Status:** Draft (Pending Review)
**Topic:** Multi-Platform Enterprise IM Integration (WeCom, DingTalk, Lark)

## 1. Executive Summary
This phase implements a Unified IM Adapter Layer for the VDIAgent. The goal is to allow VDI administrators to interact with the expert agent through their preferred enterprise messaging platforms. The system uses an abstract adapter pattern to normalize incoming messages and render platform-specific rich cards for task status and interactive VDI operations.

## 2. Architecture

### 2.1 Adapter Pattern
- **`BaseIMAdapter` (Abstract):** Defines the interface for all IM platforms.
  - `parse_incoming(request)`: Normalizes platform-specific payloads into a standard `UserMessage`.
  - `send_text(user_id, text)`: Sends a simple text reply.
  - `send_task_card(user_id, task_data)`: Renders and sends a rich completion/status card.
- **Concrete Subclasses:**
  - `WeComAdapter`: Handles XML/JSON payloads and WeCom card formats.
  - `DingTalkAdapter`: Handles DingTalk Bot API and Markdown cards.
  - `LarkAdapter`: Handles Lark's JSON-based interactive message cards.

### 2.2 Integration with VDIAgent Core
1. **Webhook Routing:** FastAPI routes `/chat/wecom`, `/chat/ding`, and `/chat/lark` to their respective adapters.
2. **Standardization:** Adapters map platform user IDs to a unified `vdi_admin_id` and pass the message to the LangGraph core.
3. **Response Handling:** When the Agent finishes or hits an interrupt, the Core calls the adapter's rendering methods to push the response back to the IM platform.

## 3. Rich Card Specifications

### 3.1 Provisioning Task Card
- **Header:** Task Status (Running/Completed/Failed).
- **Body:** VM Count, Template Name, Progress Bar (if available).
- **Actions:** "View Details" button, "Stop Task" button.

### 3.2 Troubleshooting Card
- **Header:** VM Diagnostic Report.
- **Body:** CPU/RAM Usage, SPICE Port Status, Network Latency.
- **Actions:** "Reboot VM", "Force Stop", "Open Remote Console".

## 4. Technical Stack
- **Library:** `httpx` for outgoing API calls.
- **Framework:** FastAPI for incoming webhooks.
- **Security:** Platform-specific signature verification (e.g., WeCom Token/EncodingAESKey).

## 5. Implementation Phases
1. **Phase 4.1:** Core Adapter Framework & Base Classes.
2. **Phase 4.2:** WeChat Work (WeCom) Integration.
3. **Phase 4.3:** DingTalk Integration.
4. **Phase 4.4:** Lark / Feishu Integration.
