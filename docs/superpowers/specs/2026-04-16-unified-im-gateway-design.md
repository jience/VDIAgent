# Design Spec: Unified Decoupled IM Gateway Architecture (OpenClaw Style)

**Date:** 2026-04-16
**Status:** Approved
**Topic:** Re-architecting IM and Web channels for dual-decoupling (Inbound/Outbound) and modular configuration.

## 1. Executive Summary
This design evolves the VDIAgent communication layer from a monolithic channel structure into a decoupled architecture inspired by industrial-grade agents like Hermes and OpenClaw. The goal is to separate the concerns of "Listening" (Inbound/WebSocket) from "Talking" (Outbound/REST API), while ensuring that all IM platforms are optional and the system remains fully functional via Web UI even without IM credentials.

## 2. Architecture Overview

### 2.1 Dual-Decoupled Pattern
The system is divided into three distinct layers:
1.  **Ingress (Inbound):** Passive listeners using Long Connections (WebSocket/Stream Mode). They translate raw SDK events into standard `UnifiedEvent` objects.
2.  **Orchestrator (Logic):** The `AgentService` and LangGraph logic. This layer is platform-agnostic and only deals with standard events and responses.
3.  **Egress (Outbound):** Active modular clients using REST APIs. They translate standard `UnifiedResponse` objects into platform-specific payloads and handle Token management/caching.

### 2.2 Components

#### `BaseChannel` (Interface)
Defines the contract for all platforms:
- `start_listening(event_handler)`: Starts the platform-specific long connection.
- `send(user_id, response, conversation_id)`: Orchestrates the outgoing message.

#### `PlatformClient` (Modular Clients)
Dedicated HTTP clients for each platform:
- Handles Token acquisition and caching (with 5-minute buffer).
- Enforces `trust_env=False` to bypass invalid environment proxy settings.
- Provides detailed logging for non-200 HTTP responses.

#### `IMGateway` (Registry & Router)
Central hub for channel management:
- Handles dynamic registration of optional channels.
- Provides a `broadcast_alert` capability for multi-channel notifications.
- Routes responses to the correct channel instance based on `PlatformType`.

## 3. Implementation Details

### 3.1 Error Isolation
Each IM channel is initialized within a `try...except` block in `server.py`. If a specific platform (e.g., Lark) fails due to network or credentials, the main server and other channels (Web) continue to operate normally.

### 3.2 Thread & Event Loop Management (Lark specific)
To avoid `asyncio` conflicts between the Lark SDK and FastAPI, the Lark listener will run in a dedicated `threading.Thread` with its own isolated `asyncio` event loop.

### 3.3 Configuration Strategy
All IM configurations are optional. The system checks for the presence of core keys (e.g., `LARK_APP_ID`) before attempting to start a channel.

## 4. Success Criteria
1.  **Zero-Config Web UI**: The server starts successfully with only `JWT_SECRET` and `OPENAI_API_KEY`, allowing chat via Web UI.
2.  **Modular Plug-and-Play**: Adding `LARK_APP_ID` and `LARK_APP_SECRET` enables the Lark channel without code changes.
3.  **Proxy Resilience**: Outbound messages are successfully sent even if the environment has invalid `http_proxy` variables.
4.  **Clear Logs**: Every failed REST API call logs the raw response body for easier debugging.

## 5. Deployment Impact
- **Requirements**: No new dependencies (using existing `lark-oapi`, `dingtalk-stream`, etc.).
- **Environment**: `.env.example` will be updated to reflect optional parameters.
