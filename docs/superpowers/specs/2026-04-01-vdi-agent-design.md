# Design Spec: VDIAgent - LangGraph-based VDI Expert Agent

**Date:** 2026-04-01
**Status:** Draft (Pending Review)
**Topic:** Cloud Desktop Maintenance Agent (VDI Expert)

## 1. Executive Summary
The VDIAgent is a specialized AI assistant designed for Cloud Desktop administrators. It manages a custom Libvirt-based virtualization platform using the SPICE protocol. The agent interacts with the platform's REST APIs to automate desktop provisioning, user/terminal management, and troubleshooting. It utilizes LangGraph for stateful, long-running workflows and handles asynchronous tasks via a webhook-driven event model.

## 2. System Architecture

### 2.1 Core Components
- **Orchestrator (LangGraph):** Manages the conversation flow and task state.
- **LLM Engine:** Reasoning core (e.g., GPT-4 or Claude 3.5) for understanding admin intent.
- **VDI Toolset:** A collection of Python-based LangChain tools that interface with the custom VDI Platform REST APIs.
- **State Checkpointer (PostgreSQL):** Persists graph state to allow for long-running operations and server restarts.
- **Webhook Listener (FastAPI):** Receives callbacks from the VDI platform when async tasks (e.g., batch provisioning) are completed.

### 2.2 Data Flow
1. **Request:** Admin sends a command (e.g., "Create 20 Windows 10 desktops for the HR group").
2. **Reasoning:** LLM identifies the `provision_desktops` intent and extracts parameters (count=20, group=HR).
3. **Action:** The agent calls the REST API via a Tool. The API returns a `task_id`.
4. **Wait:** The agent enters a "Waiting" state in LangGraph, notifying the user that the task has started.
5. **Callback:** When the VDI platform finishes provisioning, it sends a POST request to the VDIAgent's Webhook Listener.
6. **Resume:** The listener resumes the specific LangGraph thread using the `thread_id` associated with the `task_id`.
7. **Notify:** The agent provides a final summary to the user.

## 3. Functional Scope

### 3.1 Desktop Provisioning
- Batch creation/deletion of VMs.
- Template-based cloning.
- Resource allocation (CPU, RAM, Disk).

### 3.2 User & Terminal Management
- Binding/Unbinding users to specific VMs.
- Managing thin-client connection policies.
- User profile cleanup/reset.

### 3.3 Workflow & Tickets
- Automated ticket status updates.
- Approval workflow integration (Wait for admin approval before large-scale deletions).

### 3.4 Troubleshooting (SPICE/Libvirt)
- Diagnosing SPICE connection issues (USB, Display).
- VM status checks and basic recovery (Reboot, Reset, Force Stop).
- Network latency analysis.

## 4. Technical Stack
- **Language:** Python 3.10+
- **Frameworks:** LangChain, LangGraph, FastAPI.
- **Database:** PostgreSQL (for state persistence).
- **Client:** HTTPX (for REST API communication).
- **Validation:** Pydantic V2.

## 5. Security & Safety
- **Authentication:** Bearer tokens / API Keys for REST API access.
- **Audit Logging:** Every action taken by the agent must be logged for compliance.
- **Guardrails:** Implement threshold checks (e.g., "Ask for manual confirmation if deleting >5 desktops").

## 6. Implementation Plan (High-Level)
1. **Phase 1:** Setup LangGraph skeleton and mock REST API client.
2. **Phase 2:** Implement Provisioning and User Management tools.
3. **Phase 3:** Setup FastAPI Webhook listener and PostgreSQL checkpointer.
4. **Phase 4:** Develop SPICE troubleshooting logic and VDI knowledge base.
5. **Phase 5:** End-to-end testing with a staging VDI platform.
