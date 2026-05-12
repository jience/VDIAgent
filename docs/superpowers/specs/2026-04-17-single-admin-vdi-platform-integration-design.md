# Single-Admin VDI Platform Integration Design

## Goal

Implement a first production-grade integration path where VDIAgent talks to one real cloud desktop management platform using one administrator identity. The service will use configured platform HTTP APIs and one platform websocket connection to manage desktops, receive alerts, and handle approval/task events.

## Scope

This phase supports:

- One configured platform base URL
- One configured `X-Auth-Token`
- One configured platform websocket endpoint
- One logical platform administrator identity shared by the service
- Existing IM channels and Web UI reusing that same administrator identity

This phase does not support:

- Multiple platform administrators
- Per-IM-user platform token mapping
- Dynamic token enrollment or rotation UI

## Platform Contract

### HTTP

- Base pattern: `POST https://<platform-ip>:443/api/vdi-server/...`
- Auth header: `X-Auth-Token: <token>`
- All requests use `POST`, even for list/query actions

Example:

- `POST https://<platform-ip>:443/api/vdi-server/desktop/listDesktop`

### Websocket

- Endpoint: `wss://<platform-ip>/websocket/?EIO=3&transport=websocket`
- Used for real-time alerts, approval updates, and async task notifications

## Architecture

### 1. Configuration Layer

Add explicit runtime config:

- `VDI_BASE_URL`
- `VDI_AUTH_TOKEN`
- `VDI_WS_URL`
- optional: `VDI_HTTP_TIMEOUT`
- optional: `VDI_TLS_VERIFY`

The service starts only when required VDI config is present for real integration mode.

### 2. Real `VDIClient`

Replace the current mock implementation with a real async client built on `httpx.AsyncClient`.

Responsibilities:

- Normalize base URL and common headers
- Send `POST` requests to `/api/vdi-server/...`
- Attach `X-Auth-Token`
- Parse JSON responses
- Raise structured exceptions for platform/network/auth errors

Recommended shape:

- `_post(path: str, payload: dict | None = None) -> dict`
- `list_desktops()`
- `create_desktops(...)`
- `bind_user_to_desktop(...)`
- `list_users()`
- `get_vm_status(...)`
- `restart_vm(...)`
- `get_system_stats()`

### 3. Client Factory

Move client construction out of `tools.py`.

Add a small factory/provider that returns the configured singleton `VDIClient`. Tools and other services must depend on that provider, not on hardcoded `"http://mock"` values.

### 4. Tool Integration

Update LangChain tools to use the real client provider. This keeps agent behavior unchanged while replacing the transport underneath.

In this phase, all tools operate under the single configured platform administrator identity.

### 5. Platform Event Listener

Add a dedicated listener service for the platform websocket.

Responsibilities:

- Connect and maintain one websocket session
- Decode platform event payloads
- Convert them into internal event models
- Route alerts and async task updates back into existing IM/Web flows

Initial event classes:

- `alert`
- `approval`
- `task_status`

### 6. Event Routing

For phase 1, route all incoming platform events to the single configured administrator.

Rules:

- Alerts go directly to IM/Web notification channels
- Async task updates match existing `task_id` threads when possible
- Approval/task completion messages reuse current conversation threads when possible

## Data and State

No new administrator-binding table is needed in this phase.

Existing session/checkpoint state remains useful for:

- Web conversations
- task/thread correlation
- approval continuation

Add only lightweight in-memory mapping if needed:

- `task_id -> platform/conversation/thread metadata`

## Security

- Never commit `VDI_AUTH_TOKEN`
- Read from environment or secret manager only
- Do not log raw tokens
- Log request path, status code, and platform error summaries only

## Rollout Order

1. Implement real `VDIClient` HTTP layer
2. Replace tool mocks with real client provider
3. Add websocket listener service
4. Route alerts/task updates into IM/Web
5. Add startup validation and integration tests

## Testing

Minimum coverage:

- `VDIClient` request formatting and headers
- platform error translation
- tool layer using configured client
- websocket reconnect behavior
- task/event routing to the correct thread

## Risks

- Platform websocket payloads may need custom framing/heartbeat handling
- HTTP API may return non-standard success/error envelopes
- Async task events may require additional correlation metadata beyond `task_id`

## Deferred

- Multi-admin isolation
- Per-admin token storage
- Admin self-service token binding
- RBAC mapping between IM identity and platform roles
