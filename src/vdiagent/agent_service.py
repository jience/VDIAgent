import os
import json
import logging
import uuid
from typing import Dict, Any, Optional, List
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from vdiagent.agent import create_vdi_graph
from vdiagent.models import UnifiedEvent, PlatformType, IMEventType, UnifiedResponse, ResponseType
from vdiagent.gateway import gateway
from vdiagent.client_provider import get_vdi_client
from vdiagent.transcription import transcribe_audio
from vdiagent.i18n import get_i18n_text

logger = logging.getLogger("vdiagent.agent_service")
TASK_STATUS_EVENT_TYPES = {"task.status", "task_status", "task-status"}
PLATFORM_NOTIFY_EVENT_NAME = "notify"
TERMINAL_TASK_STATUSES = {
    "finished",
    "completed",
    "success",
    "succeeded",
    "failed",
    "error",
    "rejected",
    "cancelled",
    "canceled",
}


def build_agent_thread_id(platform: PlatformType, conversation_id: str) -> str:
    return f"{platform.value}:{conversation_id}"


def build_response_message_id() -> str:
    return uuid.uuid4().hex

class AgentService:
    def __init__(self):
        self.graph = create_vdi_graph()
        self._task_context_by_id: Dict[str, Dict[str, Any]] = {}

    def reset_graph(self):
        self.graph = create_vdi_graph()
        self._task_context_by_id = {}
        return self.graph

    def register_task_context(
        self,
        task_id: str,
        platform: PlatformType,
        user_id: str,
        conversation_id: str,
    ):
        if not task_id:
            return

        self._task_context_by_id[task_id] = {
            "platform": platform,
            "user_id": user_id,
            "conversation_id": conversation_id,
        }

    def get_task_context(self, task_id: str) -> Optional[Dict[str, Any]]:
        return self._task_context_by_id.get(task_id)

    def clear_task_context(self, task_id: str):
        self._task_context_by_id.pop(task_id, None)

    async def handle_platform_event(self, event: Dict[str, Any]) -> bool:
        event_type = str(event.get("event_type") or "").strip().lower()
        task_id = event.get("task_id")
        status = event.get("status")

        if (not event_type or event_type in TASK_STATUS_EVENT_TYPES) and task_id and status:
            return await self._handle_task_status_event(event, task_id, status)

        notification = self._parse_platform_notification(event)
        if not notification:
            return False

        if notification["kind"] == "alert":
            return await self._handle_platform_alert(notification)
        if notification["kind"] == "workflow":
            return await self._handle_platform_workflow(notification)
        if notification["kind"] == "workflow_result":
            return await self._handle_workflow_result_event(notification)
        if notification["kind"] == "fault":
            return await self._handle_platform_fault(notification)
        return False

    async def process_event(self, event: UnifiedEvent):
        """Processes a unified event from any platform."""
        logger.info(f"Processing event from {event.platform.value} (User: {event.user_id}, Type: {event.event_type.value})")
        # Map conversation to thread_id
        thread_id = build_agent_thread_id(event.platform, event.conversation_id)
        config = {
            "configurable": {
                "thread_id": thread_id,
                "user_id": event.user_id,
                "platform": event.platform.value
            }
        }

        # Handle Callbacks (Approvals)
        if event.event_type == IMEventType.CALLBACK:
            await self._handle_callback(event, config)
            return

        # Handle Messages
        if event.event_type == IMEventType.MESSAGE:
            text = event.text
            if event.audio_bytes:
                text = await transcribe_audio(event.audio_bytes)
            
            if text:
                await self._run_agent(event, text, config)

    async def _handle_callback(self, event: UnifiedEvent, config: dict):
        if self._is_platform_workflow_callback(event.callback_key):
            await self._handle_platform_workflow_callback(event)
            return

        decision = "approved" if "approve" in event.callback_key else "rejected"
        thread_id = config["configurable"]["thread_id"]
        logger.info(f"Handling callback for {thread_id}: {decision}")
        
        if decision == "approved":
            # Resume the graph
            await self.graph.aupdate_state(config, None, as_node="wait_for_approval")
            async for _, _ in self._stream_graph_updates(event, None, config):
                pass
            await self._get_registered_state(event, config)
        else:
            rejected_messages = await self._build_rejected_tool_messages(config)
            await self.graph.aupdate_state(config, {"messages": rejected_messages}, as_node="wait_for_approval")
        
        response = UnifiedResponse(
            response_type=ResponseType.TEXT,
            content=f"Task {decision}.",
            message_id=build_response_message_id(),
        )

        if event.message_id:
            # 更新原有卡片，移除按钮
            update_response = UnifiedResponse(
                response_type=ResponseType.APPROVAL_CARD,
                title=f"VDI 审批已{ '批准' if decision == 'approved' else '驳回' }",
                content=f"**结果**: {'已批准' if decision == 'approved' else '已驳回'}",
                level="success" if decision == "approved" else "error",
                buttons=[]
            )
            await gateway.update_response(event.platform, event.message_id, update_response)
        else:
            await gateway.send_response(event.user_id, event.platform, response, conversation_id=event.conversation_id)

    async def _run_agent(self, event: UnifiedEvent, text: str, config: dict):
        logger.info(f"Running agent for {event.platform.value} (Input: {text[:50]}...)")
        try:
            async for output, state in self._stream_graph_updates(
                event,
                {"messages": [HumanMessage(content=text)]},
                config,
            ):
                if state.next and "wait_for_approval" in state.next:
                    logger.info(f"Interrupt detected (wait_for_approval) for {config['configurable']['thread_id']}")
                    await self._send_approval_request(event, state, config)
                    return

            final_state = await self._get_registered_state(event, config)
            messages = final_state.values.get("messages", [])
            if messages:
                last_msg = messages[-1]
                if isinstance(last_msg, AIMessage) and last_msg.content:
                    logger.info(f"Sending final response to {event.platform.value}")
                    response = UnifiedResponse(
                        response_type=ResponseType.TEXT,
                        content=last_msg.content,
                        message_id=build_response_message_id(),
                    )
                    await gateway.send_response(event.user_id, event.platform, response, conversation_id=event.conversation_id)
        except Exception as e:
            logger.error(f"Error in AgentService for {event.platform}: {e}", exc_info=True)
            error_response = UnifiedResponse(
                response_type=ResponseType.TEXT,
                content=f"⚠️ {get_i18n_text('error_occurred')}: {str(e)}",
                message_id=build_response_message_id(),
            )
            await gateway.send_response(
                event.user_id,
                event.platform,
                error_response,
                conversation_id=event.conversation_id,
            )

    async def _handle_task_status_event(self, event: Dict[str, Any], task_id: str, status: Any) -> bool:
        task_context = self.get_task_context(task_id)
        if not task_context:
            logger.warning("No task context found for platform event task_id=%s", task_id)
            return False

        platform = self._normalize_platform(task_context["platform"])
        conversation_id = task_context["conversation_id"]
        thread_id = build_agent_thread_id(platform, conversation_id)
        is_terminal = self._is_terminal_status(status)
        message = self._format_task_status_message(task_id, status, event.get("message"))
        config = {
            "configurable": {
                "thread_id": thread_id,
                "user_id": task_context["user_id"],
                "platform": platform.value,
            }
        }
        update = {
            "messages": [AIMessage(content=message)],
            "task_id": None if is_terminal else task_id,
        }

        await self.graph.aupdate_state(config, update, as_node="wait_for_platform")

        response = UnifiedResponse(
            response_type=ResponseType.TEXT,
            content=message,
            message_id=build_response_message_id(),
        )
        await gateway.send_response(
            task_context["user_id"],
            platform,
            response,
            conversation_id=conversation_id,
        )

        if is_terminal:
            self.clear_task_context(task_id)

        return True

    def _parse_platform_notification(self, event: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        if str(event.get("event_name") or "").strip().lower() != PLATFORM_NOTIFY_EVENT_NAME:
            return None

        result = event.get("result")
        if not isinstance(result, dict):
            return None

        event_name = result.get("event")
        payload = result.get("payload") or {}
        if event_name == "monitor.alarm.event":
            return {
                "kind": "alert",
                "event": event_name,
                "message_id": result.get("messageId"),
                "create_time": result.get("createTime"),
                "payload": payload,
            }

        if event_name == "vdi.workflow.create":
            resources = payload.get("resources", [])
            resource_id = resources[0].get("resourceId") if resources else None
            return {
                "kind": "workflow",
                "event": event_name,
                "workflow_id": resource_id,
                "message_id": result.get("messageId"),
                "create_time": result.get("createTime"),
                "payload": payload,
            }

        if event_name == "vdi.fault.create":
            resources = payload.get("resources", [])
            resource_id = resources[0].get("resourceId") if resources else None
            return {
                "kind": "fault",
                "event": event_name,
                "fault_id": resource_id,
                "task_id": result.get("taskId"),
                "message_id": result.get("messageId"),
                "create_time": result.get("createTime"),
                "payload": payload,
            }

        if event_name in ["vdi.workflow.approval", "vdi.workflow.reject"]:
            resources = payload.get("resources", [])
            resource_id = resources[0].get("resourceId") if resources else None
            return {
                "kind": "workflow_result",
                "event": event_name,
                "workflow_id": resource_id,
                "status": "approval" if event_name == "vdi.workflow.approval" else "reject",
                "message_id": result.get("messageId"),
                "payload": payload,
            }

        return None

    async def _handle_platform_alert(self, notification: Dict[str, Any]) -> bool:
        events_data = notification["payload"].get("eventsData") or {}
        high_count = int(((events_data.get("H") or {}).get("num")) or 0)
        low_count = int(((events_data.get("L") or {}).get("num")) or 0)
        level = "critical" if high_count > 0 else "warning"
        content = (
            f"事件: {notification['event']}\n"
            f"时间: {notification.get('create_time') or '-'}\n"
            f"严重: {high_count}\n"
            f"提醒: {low_count}\n"
            f"区域: {notification['payload'].get('regionId') or '-'}\n"
            f"可用区: {notification['payload'].get('zoneId') or '-'}"
        )
        response = UnifiedResponse(
            response_type=ResponseType.ALERT_CARD,
            title=get_i18n_text("im_alert_title"),
            content=content,
            level=level,
            message_id=build_response_message_id(),
            target_id=notification.get("message_id"),
        )
        return await self._broadcast_platform_notification(response)

    async def _handle_platform_workflow(self, notification: Dict[str, Any]) -> bool:
        workflow_id = notification.get("workflow_id")
        resources = notification["payload"].get("resources") or []
        resource_lines = []
        for resource in resources:
            resource_lines.append(
                f"- {resource.get('resourceName') or '-'} ({resource.get('resourceType') or '-'})"
            )
        resource_text = "\n".join(resource_lines) if resource_lines else "- 无"
        content = (
            f"事件: {notification['event']}\n"
            f"流程ID: {workflow_id or '-'}\n"
            f"时间: {notification.get('create_time') or '-'}\n"
            f"资源:\n{resource_text}"
        )
        response = UnifiedResponse(
            response_type=ResponseType.TASK_CARD,
            title="📝 VDI 审批待处理",
            content=content,
            message_id=build_response_message_id(),
            target_id=workflow_id,
            buttons=[
                {"title": get_i18n_text("im_btn_approve"), "key": f"platform_workflow:approval:{workflow_id}"},
                {"title": get_i18n_text("im_btn_reject"), "key": f"platform_workflow:reject:{workflow_id}"},
            ],
        )
        
        # 广播通知并捕获各平台发送结果
        admin_user_id = os.getenv("ADMIN_IM_USER_ID")
        if not admin_user_id:
            logger.warning("ADMIN_IM_USER_ID is not configured; platform notification skipped")
            return False

        sent_any = False
        for platform in [PlatformType.LARK, PlatformType.DINGTALK, PlatformType.WECOM]:
            try:
                gateway.get_channel(platform)
                send_result = await gateway.send_response(admin_user_id, platform, response, conversation_id=None)
                
                # 保存 workflow_id -> message_id 的映射，以便后续收到结果时更新
                # 注意：飞书返回的数据在 'data' -> 'message_id'
                actual_msg_id = None
                if platform == PlatformType.LARK and isinstance(send_result, dict):
                    actual_msg_id = send_result.get("data", {}).get("message_id")
                
                if actual_msg_id and workflow_id:
                    self.register_task_context(
                        f"workflow:{workflow_id}", 
                        platform, 
                        admin_user_id, 
                        actual_msg_id # 临时复用 conversation_id 字段存放 message_id
                    )
                sent_any = True
            except (ValueError, Exception) as e:
                continue

        return sent_any

    async def _handle_platform_fault(self, notification: Dict[str, Any]) -> bool:
        fault_id = notification.get("fault_id")
        resources = notification["payload"].get("resources") or []
        resource_lines = []
        for resource in resources:
            resource_lines.append(
                f"- {resource.get('resourceName') or '-'} ({resource.get('resourceType') or '-'})"
            )
        resource_text = "\n".join(resource_lines) if resource_lines else "- 无"
        content = (
            f"事件: {notification['event']}\n"
            f"工单ID: {fault_id or '-'}\n"
            f"任务ID: {notification.get('task_id') or '-'}\n"
            f"时间: {notification.get('create_time') or '-'}\n"
            f"资源:\n{resource_text}"
        )
        response = UnifiedResponse(
            response_type=ResponseType.TASK_CARD,
            title="🛠️ VDI 工单通知",
            content=content,
            level="info",
            message_id=build_response_message_id(),
            target_id=fault_id,
            buttons=[],
        )
        return await self._broadcast_platform_notification(response)

    async def _handle_workflow_result_event(self, notification: Dict[str, Any]) -> bool:
        workflow_id = notification.get("workflow_id")
        status = notification.get("status")
        status_text = "已批准" if status == "approval" else "已驳回"
        
        # 查找之前的上下文，定位原始卡片
        context = self.get_task_context(f"workflow:{workflow_id}")
        if not context:
            logger.warning(f"No original card found for workflow {workflow_id}")
            return False
            
        platform = context["platform"]
        admin_user_id = context["user_id"]
        original_msg_id = context["conversation_id"] # 我们之前存放在这里
        
        update_response = UnifiedResponse(
            response_type=ResponseType.TASK_CARD,
            title=f"📝 VDI 审批{status_text}",
            content=f"**流程ID**: {workflow_id}\n**处理结果**: {status_text}\n**当前状态**: 平台同步完成",
            level="success" if status == "approval" else "error",
            buttons=[] # 移除按钮
        )
        
        await gateway.update_response(platform, original_msg_id, update_response)
        logger.info(f"Updated card for workflow {workflow_id} on {platform.value}")
        
        # 处理完毕后清理上下文
        self.clear_task_context(f"workflow:{workflow_id}")
        return True

    async def _broadcast_platform_notification(self, response: UnifiedResponse) -> bool:
        admin_user_id = os.getenv("ADMIN_IM_USER_ID")
        if not admin_user_id:
            logger.warning("ADMIN_IM_USER_ID is not configured; platform notification skipped")
            return False

        sent = False
        for platform in [PlatformType.LARK, PlatformType.DINGTALK, PlatformType.WECOM]:
            try:
                gateway.get_channel(platform)
            except ValueError:
                continue

            await gateway.send_response(admin_user_id, platform, response, conversation_id=None)
            sent = True

        if not sent:
            logger.warning("No IM channel available for platform notification delivery")
        return sent

    @staticmethod
    def _is_platform_workflow_callback(callback_key: Optional[str]) -> bool:
        return bool(callback_key and str(callback_key).startswith("platform_workflow:"))

    async def _handle_platform_workflow_callback(self, event: UnifiedEvent):
        _, status, workflow_id = str(event.callback_key).split(":", 2)
        description = (
            "Approved via IM card" if status == "approval" else "Rejected via IM card"
        )
        client = get_vdi_client()
        await client.handle_workflow([workflow_id], status, description)

        status_text = "已批准" if status == "approval" else "已驳回"
        
        if event.message_id:
            # 更新原有卡片，移除按钮并显示结果
            update_response = UnifiedResponse(
                response_type=ResponseType.TASK_CARD,
                title=f"📝 VDI 审批{status_text}",
                content=f"**流程ID**: {workflow_id}\n**处理结果**: {status_text}\n**处理人**: {event.user_id}",
                level="success" if status == "approval" else "error",
                message_id=event.message_id,
                buttons=[] # 移除按钮
            )
            await gateway.update_response(event.platform, event.message_id, update_response)
        else:
            # 回退：发送新消息
            response = UnifiedResponse(
                response_type=ResponseType.TEXT,
                content=f"Workflow {workflow_id} {status} submitted.",
                message_id=build_response_message_id(),
            )
            await gateway.send_response(
                event.user_id,
                event.platform,
                response,
                conversation_id=event.conversation_id,
            )

    async def _send_approval_request(self, event: UnifiedEvent, state: Any, config: dict):
        last_msg = state.values["messages"][-1]
        tool_call = last_msg.tool_calls[0] if hasattr(last_msg, "tool_calls") and last_msg.tool_calls else {}
        tool_name = tool_call.get("name", "Action")
        
        response = UnifiedResponse(
            response_type=ResponseType.APPROVAL_CARD,
            title=get_i18n_text("im_approval_title"),
            content=f"The agent wants to perform: {tool_name}. Please approve or reject.",
            message_id=build_response_message_id(),
            thread_id=config["configurable"]["thread_id"],
            buttons=[
                {"title": get_i18n_text("im_btn_approve"), "key": "approve"},
                {"title": get_i18n_text("im_btn_reject"), "key": "reject"}
            ]
        )
        await gateway.send_response(event.user_id, event.platform, response, conversation_id=event.conversation_id)

    async def _build_rejected_tool_messages(self, config: dict) -> List[ToolMessage]:
        state = await self.graph.aget_state(config)
        messages = (getattr(state, "values", None) or {}).get("messages") or []
        last_message = messages[-1] if messages else None
        tool_calls = getattr(last_message, "tool_calls", None) or []
        rejected_messages = []
        for tool_call in tool_calls:
            tool_call_id = tool_call.get("id") if isinstance(tool_call, dict) else None
            if tool_call_id:
                rejected_messages.append(
                    ToolMessage(
                        content="Operation rejected by administrator.",
                        tool_call_id=tool_call_id,
                    )
                )

        if not rejected_messages:
            rejected_messages.append(
                AIMessage(content="Operation rejected by administrator.")
            )
        return rejected_messages

    async def _stream_graph_updates(self, event: UnifiedEvent, graph_input: Any, config: dict):
        async for output in self.graph.astream(graph_input, config, stream_mode="updates"):
            state = await self.graph.aget_state(config)
            self._register_task_context_from_state(event, state, output)
            yield output, state

    async def _get_registered_state(self, event: UnifiedEvent, config: dict):
        state = await self.graph.aget_state(config)
        self._register_task_context_from_state(event, state)
        return state

    def _register_task_context_from_state(self, event: UnifiedEvent, state: Any, output: Optional[Any] = None):
        task_id = self._extract_task_id(output)
        values = getattr(state, "values", None) or {}
        if not task_id:
            task_id = values.get("task_id")
        if task_id:
            self.register_task_context(task_id, event.platform, event.user_id, event.conversation_id)

    def _extract_task_id(self, payload: Any) -> Optional[str]:
        if isinstance(payload, ToolMessage):
            return self._extract_task_id_from_content(payload.content)

        if isinstance(payload, dict):
            raw_task_id = payload.get("task_id")
            if isinstance(raw_task_id, str) and raw_task_id:
                return raw_task_id
            for value in payload.values():
                task_id = self._extract_task_id(value)
                if task_id:
                    return task_id
            return None

        if isinstance(payload, list):
            for item in payload:
                task_id = self._extract_task_id(item)
                if task_id:
                    return task_id
            return None

        return self._extract_task_id_from_content(payload)

    @staticmethod
    def _extract_task_id_from_content(content: Any) -> Optional[str]:
        if isinstance(content, dict):
            task_id = content.get("task_id")
            return task_id if isinstance(task_id, str) and task_id else None

        if not isinstance(content, str):
            return None

        try:
            data = json.loads(content)
        except (TypeError, ValueError):
            return None

        if not isinstance(data, dict):
            return None

        task_id = data.get("task_id")
        return task_id if isinstance(task_id, str) and task_id else None

    @staticmethod
    def _normalize_platform(platform: Any) -> PlatformType:
        return platform if isinstance(platform, PlatformType) else PlatformType(platform)

    @staticmethod
    def _is_terminal_status(status: Any) -> bool:
        return str(status).strip().lower() in TERMINAL_TASK_STATUSES

    @staticmethod
    def _format_task_status_message(task_id: str, status: Any, detail: Optional[str] = None) -> str:
        message = f"Task {task_id} status: {status}"
        if detail:
            message = f"{message}. {detail}"
        return message

agent_service = AgentService()
