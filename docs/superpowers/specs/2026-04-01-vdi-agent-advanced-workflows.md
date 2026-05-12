# Design Spec: VDIAgent - Proactive Workflows (Phase 5)

**Date:** 2026-04-01
**Status:** Draft (Pending Review)
**Topic:** Inspection, Monitoring Alerts, and IM-based Approvals

## 1. Executive Summary
This phase enhances the VDIAgent with proactive capabilities. It adds support for receiving external monitoring alerts via webhooks, generating comprehensive VDI system inspection reports, and implementing an IM-based approval workflow for sensitive operations.

## 2. Proactive Monitoring Alerts (Push Model)
### 2.1 Alert Ingestion
- **Endpoint:** `POST /alerts`
- **Payload:** JSON containing `platform` (optional), `level` (warning/critical), `target_id` (VM/Host ID), and `description`.
- **Logic:** 
  1. The server receives the alert.
  2. It identifies the relevant VDI administrator(s).
  3. It uses the `Unified IM Adapter Layer` to push an **Alert Card** to the admin's IM (WeCom/DingTalk/Lark).
  4. The card includes interactive buttons: "Acknowledge", "Check VM Status", "Reboot".

## 3. Smart System Inspection
### 3.1 Inspection Engine
- **Trigger:** Scheduled task (Cron) or User command ("Run full check").
- **API Integration:** The Agent calls the Cloud Desktop Platform's REST APIs (e.g., `/stats/hosts`, `/vms/health`, `/storage/status`) to gather real-time data.
- **Metrics Collected:**
  - Host Health: CPU/RAM usage of KVM nodes.
  - VM Connectivity: SPICE port availability and estimated latency.
  - Storage: Disk image capacity and I/O wait times.
- **Reporting:** Generates a Markdown-formatted **Inspection Report Card** with a summary of found issues.

## 4. IM-based Approval Workflows
### 4.1 Sensitive Operations
- Operations like `delete_desktop` or `batch_provision > 100` will trigger an approval.
- **Flow:**
  1. LangGraph hits a specialized `wait_for_approval` node with an `interrupt`.
  2. An **Approval Card** is sent to the admin's IM.
  3. Admin clicks "Approve" or "Reject".
  4. The Webhook callback from the IM platform resumes the graph with the approval decision.

## 5. Implementation Phases
1. **Phase 5.1:** Proactive Alerting (Server Endpoint & IM Push).
2. **Phase 5.2:** Inspection Tool & Reporting Logic.
3. **Phase 5.3:** LangGraph Approval Node & State Handling.
