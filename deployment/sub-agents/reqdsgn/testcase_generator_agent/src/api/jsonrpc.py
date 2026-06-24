"""
JSON-RPC 2.0 Handler for A2A Protocol

Implements the A2A protocol JSON-RPC methods:
- message/send: Send a message to the agent
- message/stream: Stream a message response
- tasks/get: Get task status
- tasks/cancel: Cancel a task

Supports all 34 content types from PHTNAI_ORCHESTRATION_SCHEMA_v8:
- Multimodal inputs (text, images, audio, video)
- Artifacts (files, binary data)
- Streaming responses (SSE, delta updates)
- All encoding formats (utf-8, base64, gzip)

Includes OTEL-compatible logging with X-PHTN-Agent-ID support.
"""

import asyncio
import json
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Union
from dataclasses import dataclass, field, asdict

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel

from ..observability.otel_logging import get_logger, get_trace_context
from ..core.content_types import (
    ContentType,
    ContentEncoding,
    ContentEnvelope,
    Artifact,
    MultimodalInput,
    MultimodalPart,
    DEFAULT_MIME_TYPES,
)
from ..core.content_processor import get_content_processor

logger = get_logger(__name__)

router = APIRouter()


def _utc_now() -> str:
    """ISO-8601 UTC timestamp ending in 'Z'."""
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


@dataclass
class Part:
    """
    A2A Message Part with full content type support.
    
    Supports:
    - text: Plain text content
    - image: Image data (inline base64 or URI)
    - audio: Audio data (inline base64 or URI)
    - video: Video data (inline base64 or URI)
    - file: File reference
    - data: Structured JSON data
    """
    kind: str = "text"
    text: Optional[str] = None
    data: Optional[Dict[str, Any]] = None
    mimeType: Optional[str] = None
    uri: Optional[str] = None
    inlineData: Optional[Dict[str, Any]] = None  # {mimeType, data}
    encoding: Optional[str] = None


@dataclass 
class Message:
    """A2A Message with multimodal support."""
    role: str
    parts: List[Dict[str, Any]]
    messageId: Optional[str] = None
    contentType: Optional[str] = None  # Overall content type
    
    def __post_init__(self):
        if self.messageId is None:
            self.messageId = str(uuid.uuid4())


@dataclass
class Task:
    """A2A Task with artifact support."""
    id: str
    status: str
    messages: List[Dict[str, Any]] = field(default_factory=list)
    artifacts: List[Dict[str, Any]] = field(default_factory=list)
    contextId: Optional[str] = None
    createdAt: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"))
    updatedAt: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"))
    metadata: Dict[str, Any] = field(default_factory=dict)


_tasks: Dict[str, Task] = {}


class JSONRPCRequest(BaseModel):
    """JSON-RPC 2.0 Request."""
    jsonrpc: str = "2.0"
    method: str
    params: Optional[Dict[str, Any]] = None
    id: Optional[Union[str, int]] = None


class JSONRPCResponse(BaseModel):
    """JSON-RPC 2.0 Response."""
    jsonrpc: str = "2.0"
    result: Optional[Any] = None
    error: Optional[Dict[str, Any]] = None
    id: Optional[Union[str, int]] = None


def create_error_response(
    id: Optional[Union[str, int]],
    code: int,
    message: str,
    data: Optional[Any] = None
) -> Dict[str, Any]:
    """Create a JSON-RPC error response."""
    error = {"code": code, "message": message}
    if data is not None:
        error["data"] = data
    return {
        "jsonrpc": "2.0",
        "error": error,
        "id": id
    }


def create_success_response(
    id: Optional[Union[str, int]],
    result: Any
) -> Dict[str, Any]:
    """Create a JSON-RPC success response."""
    return {
        "jsonrpc": "2.0",
        "result": result,
        "id": id
    }


def _task_to_response(task: Task) -> Dict[str, Any]:
    """Serialize a Task to the A2A v2 response envelope."""
    resp: Dict[str, Any] = {
        "id": task.id,
        "contextId": task.contextId,
        "status": {
            "state": task.status,
            "timestamp": task.updatedAt,
        },
        "messages": task.messages,
        "artifacts": task.artifacts,
    }
    if task.metadata:
        resp["metadata"] = task.metadata
    return resp


async def _execute_agent_task(
    task: Task,
    app_state: Any,
    user_message: Dict[str, Any],
    parts: List[Dict[str, Any]],
    user_text: str,
    has_multimodal: bool,
    input_content_types: List[str],
    mm_input: Any,
) -> None:
    """Background coroutine that drives the task through working → completed/failed."""
    content_processor = get_content_processor()
    trace_ctx = get_trace_context()
    agent = getattr(app_state, "agent", None)
    config = getattr(app_state, "config", None)

    task.status = "working"
    task.updatedAt = _utc_now()

    response_text = ""
    response_parts: List[Dict[str, Any]] = []
    response_artifacts: List[Dict[str, Any]] = []
    response_content_type = ContentType.TEXT

    if agent and config:
        try:
            logger.info(f"🤖 Executing agent: {config.name} (agent_id={config.agent_id})")
            await agent.initialize()

            if has_multimodal:
                from ..core.agent import AgentInput, AgentContext
                agent_input = AgentInput(
                    content=mm_input.to_dict(),
                    content_type=ContentType.JSON_OBJECT,
                    context=AgentContext(request_id=task.id),
                )
                result = await agent.execute(agent_input)
            else:
                result = await agent.execute(user_text)

            if result.success and result.content:
                output_result = content_processor.process_output(result.content)
                response_content_type = output_result.content_type

                if output_result.content_type == ContentType.TEXT:
                    response_text = str(result.content)
                    response_parts = [{"kind": "text", "text": response_text}]
                elif output_result.content_type in [ContentType.JSON_OBJECT, ContentType.JSON_ARRAY]:
                    response_text = str(result.content) if isinstance(result.content, str) else ""
                    response_parts = [{"kind": "data", "data": result.content, "mimeType": "application/json"}]
                    if response_text:
                        response_parts.insert(0, {"kind": "text", "text": response_text})
                elif output_result.content_type == ContentType.MARKDOWN:
                    response_text = str(result.content)
                    response_parts = [{"kind": "text", "text": response_text, "mimeType": "text/markdown"}]
                elif output_result.content_type == ContentType.IMAGE:
                    response_parts = [{"kind": "image", "inlineData": {"mimeType": output_result.mime_type, "data": output_result.data if isinstance(output_result.data, str) else ""}}]
                else:
                    response_text = str(result.content)
                    response_parts = [{"kind": "text", "text": response_text}]

                if hasattr(result, "metadata") and result.metadata.get("artifacts"):
                    response_artifacts.extend(result.metadata["artifacts"])

                logger.info(
                    f"✅ Agent execution successful: output_length={len(response_text)}, "
                    f"content_type={response_content_type.value}, artifacts={len(response_artifacts)}"
                )
            else:
                guardrail_result = result.metadata.get("guardrail_result") if result.metadata else None
                is_governance_block = (
                    guardrail_result
                    and not guardrail_result.get("passed", True)
                    and guardrail_result.get("action") in ("block", "BLOCK")
                )

                if is_governance_block:
                    violation_reason = guardrail_result.get("reason", "Policy violation")
                    rule_id = guardrail_result.get("rule_id", "")
                    severity = guardrail_result.get("severity", "high")
                    phase = "pre-execution" if "Input" in (result.error or "") else "post-execution"

                    response_text = (
                        f"Request blocked by governance policy ({phase}).\n\n"
                        f"Policy: {rule_id}\nReason: {violation_reason}\n"
                        f"Severity: {severity}\nAction: BLOCK\n\n"
                        f"Please remove restricted content and try again."
                    )
                    response_parts = [{"kind": "text", "text": response_text}]
                    agent_msg = {"messageId": str(uuid.uuid4()), "role": "agent", "parts": response_parts, "metadata": {"contentType": "TEXT"}}
                    task.status = "failed"
                    task.messages = [user_message, agent_msg]
                    task.metadata["governance_violation"] = {
                        "rule_id": rule_id, "reason": violation_reason,
                        "severity": severity, "action": "BLOCK",
                        "phase": phase.upper().replace("-", "_"),
                    }
                    task.metadata["error_type"] = "GovernanceViolation"
                    task.updatedAt = _utc_now()
                    logger.warning(f"🛡️ Governance blocked: rule={rule_id}, reason={violation_reason}")
                    return

                response_text = f"I am the {config.name}. "
                if result.error:
                    response_text += f"(Note: {result.error})"
                    logger.warning(f"⚠️ Agent execution warning: {result.error}")
                else:
                    response_text += "How can I assist you today?"
                response_parts = [{"kind": "text", "text": response_text}]

        except Exception as e:
            logger.error(f"❌ Agent execution error: {e}", exc_info=True)
            task.status = "failed"
            task.messages = [user_message, {"messageId": str(uuid.uuid4()), "role": "agent", "parts": [{"kind": "text", "text": f"Internal error: {e}"}]}]
            task.updatedAt = _utc_now()
            return
    else:
        logger.warning("⚠️ No agent or config available in app state")
        response_text = "How can I assist you today?"
        response_parts = [{"kind": "text", "text": response_text}]

    agent_message = {
        "messageId": str(uuid.uuid4()),
        "role": "agent",
        "parts": response_parts,
        "metadata": {
            "contentType": response_content_type.value,
            "mimeType": DEFAULT_MIME_TYPES.get(response_content_type, "text/plain"),
        },
    }

    task.status = "completed"
    task.messages = [user_message, agent_message]
    task.artifacts = response_artifacts
    task.metadata.update({
        "inputContentTypes": input_content_types,
        "outputContentType": response_content_type.value,
        "multimodal": has_multimodal,
    })
    task.updatedAt = _utc_now()

    logger.info(
        f"📤 message/send completed: task_id={task.id}, status=completed, "
        f"output_type={response_content_type.value}, artifacts={len(response_artifacts)}"
    )


async def handle_message_send(params: Dict[str, Any], app_state: Any) -> Dict[str, Any]:
    """
    Handle message/send — A2A v2 compliant with async task lifecycle.

    Flow: submitted → working → completed | failed.
    For short-lived agents the response returns in ``completed`` state.
    Callers may poll via ``tasks/get`` for long-running tasks.
    """
    trace_ctx = get_trace_context()
    content_processor = get_content_processor()

    message_data = params.get("message", {})
    context_id = params.get("contextId") or str(uuid.uuid4())

    parts = message_data.get("parts", [])
    if not parts:
        text_content = message_data.get("text", "")
        if text_content:
            parts = [{"kind": "text", "text": text_content}]

    mm_input = content_processor.parse_a2a_parts(parts)

    user_text = ""
    has_multimodal = False
    input_content_types: List[str] = []

    for part in mm_input.parts:
        if part.type == ContentType.TEXT:
            user_text = part.data or ""
        else:
            has_multimodal = True
        input_content_types.append(part.type.value if isinstance(part.type, ContentType) else str(part.type))

    task_id = str(uuid.uuid4())

    logger.info(
        f"📨 message/send: task_id={task_id}, context_id={context_id}, "
        f"input_length={len(user_text)}, multimodal={has_multimodal}, "
        f"content_types={input_content_types}"
    )

    user_message = {
        "messageId": str(uuid.uuid4()),
        "role": "user",
        "parts": parts,
        "metadata": {
            "contentTypes": input_content_types,
            "multimodal": has_multimodal,
            "partCount": len(parts),
        },
    }

    task = Task(
        id=task_id,
        status="submitted",
        contextId=context_id,
        messages=[user_message],
        metadata={"inputContentTypes": input_content_types, "multimodal": has_multimodal},
    )
    _tasks[task_id] = task

    await _execute_agent_task(
        task, app_state, user_message, parts,
        user_text, has_multimodal, input_content_types, mm_input,
    )

    return _task_to_response(task)


async def handle_tasks_get(params: Dict[str, Any]) -> Dict[str, Any]:
    """Handle tasks/get method — returns current task state."""
    task_id = params.get("id")
    if not task_id:
        raise ValueError("Task ID is required")
    task = _tasks.get(task_id)
    if not task:
        raise ValueError(f"Task not found: {task_id}")
    return _task_to_response(task)


async def handle_tasks_cancel(params: Dict[str, Any]) -> Dict[str, Any]:
    """Handle tasks/cancel method."""
    task_id = params.get("id")
    if not task_id:
        raise ValueError("Task ID is required")
    task = _tasks.get(task_id)
    if not task:
        raise ValueError(f"Task not found: {task_id}")
    if task.status in ("completed", "failed", "canceled"):
        raise ValueError(f"Task {task_id} is already in terminal state: {task.status}")
    task.status = "canceled"
    task.updatedAt = _utc_now()
    return _task_to_response(task)


async def handle_agent_card(app_state: Any, request: Request) -> Dict[str, Any]:
    """Handle agent/card method — returns the A2A v2 agent card."""
    from .app import generate_agent_card
    app = request.app
    return generate_agent_card(app, request)


async def handle_message_stream(params: Dict[str, Any], app_state: Any) -> StreamingResponse:
    """
    Handle message/stream — returns Server-Sent Events (SSE).

    Event sequence:
      1. ``status`` event (state=submitted)
      2. ``status`` event (state=working)
      3. ``status`` event (state=completed) with final messages/artifacts
    """
    content_processor = get_content_processor()

    message_data = params.get("message", {})
    context_id = params.get("contextId") or str(uuid.uuid4())

    parts = message_data.get("parts", [])
    if not parts:
        text_content = message_data.get("text", "")
        if text_content:
            parts = [{"kind": "text", "text": text_content}]

    mm_input = content_processor.parse_a2a_parts(parts)

    user_text = ""
    has_multimodal = False
    input_content_types: List[str] = []
    for part in mm_input.parts:
        if part.type == ContentType.TEXT:
            user_text = part.data or ""
        else:
            has_multimodal = True
        input_content_types.append(part.type.value if isinstance(part.type, ContentType) else str(part.type))

    task_id = str(uuid.uuid4())
    user_message = {
        "messageId": str(uuid.uuid4()),
        "role": "user",
        "parts": parts,
        "metadata": {"contentTypes": input_content_types, "multimodal": has_multimodal, "partCount": len(parts)},
    }

    task = Task(
        id=task_id, status="submitted", contextId=context_id,
        messages=[user_message],
        metadata={"inputContentTypes": input_content_types, "multimodal": has_multimodal},
    )
    _tasks[task_id] = task

    async def _sse_generator():
        yield f"event: status\ndata: {json.dumps(_task_to_response(task))}\n\n"

        await _execute_agent_task(
            task, app_state, user_message, parts,
            user_text, has_multimodal, input_content_types, mm_input,
        )

        yield f"event: status\ndata: {json.dumps(_task_to_response(task))}\n\n"

    return StreamingResponse(_sse_generator(), media_type="text/event-stream")


# ── Push notification stubs (A2A v2 optional capability) ──────────────
_push_configs: Dict[str, Dict[str, Any]] = {}


async def handle_push_notification_set(params: Dict[str, Any]) -> Dict[str, Any]:
    """Handle tasks/pushNotification/set — registers a webhook for task updates."""
    task_id = params.get("id")
    if not task_id:
        raise ValueError("Task ID is required")
    if task_id not in _tasks:
        raise ValueError(f"Task not found: {task_id}")
    push_url = params.get("pushNotificationConfig", {}).get("url")
    if not push_url:
        raise ValueError("pushNotificationConfig.url is required")
    _push_configs[task_id] = {"url": push_url, "token": params.get("pushNotificationConfig", {}).get("token")}
    return {"id": task_id, "pushNotificationConfig": _push_configs[task_id]}


async def handle_push_notification_get(params: Dict[str, Any]) -> Dict[str, Any]:
    """Handle tasks/pushNotification/get — returns push config for a task."""
    task_id = params.get("id")
    if not task_id:
        raise ValueError("Task ID is required")
    cfg = _push_configs.get(task_id)
    if cfg is None:
        raise ValueError(f"No push notification configured for task: {task_id}")
    return {"id": task_id, "pushNotificationConfig": cfg}


# ══════════════════════════════════════════════════════════════════════
# JSON-RPC 2.0 Router
# ══════════════════════════════════════════════════════════════════════

@router.post("/")
async def jsonrpc_handler(request: Request):
    """
    A2A v2 JSON-RPC 2.0 endpoint.

    Supported methods:
      message/send, message/stream,
      tasks/get, tasks/cancel, tasks/list,
      tasks/pushNotification/set, tasks/pushNotification/get,
      agent/card
    """
    try:
        body = await request.json()
    except Exception as e:
        return JSONResponse(content=create_error_response(None, -32700, f"Parse error: {e}"), status_code=200)

    if isinstance(body, list):
        responses = []
        for req in body:
            response = await process_single_request(req, request)
            if response is not None:
                responses.append(response)
        return JSONResponse(content=responses, status_code=200)

    if body.get("method") == "message/stream":
        return await _handle_stream_request(body, request)

    response = await process_single_request(body, request)
    if response is None:
        return JSONResponse(content="", status_code=204)
    return JSONResponse(content=response, status_code=200)


async def _handle_stream_request(body: Dict[str, Any], request: Request):
    """Validate and dispatch message/stream as SSE."""
    if body.get("jsonrpc") != "2.0":
        return JSONResponse(content=create_error_response(body.get("id"), -32600, "jsonrpc must be '2.0'"), status_code=200)
    params = body.get("params", {})
    return await handle_message_stream(params, request.app.state)


_METHOD_DISPATCH = {
    "message/send": lambda p, s, r: handle_message_send(p, s),
    "tasks/get": lambda p, s, r: handle_tasks_get(p),
    "tasks/cancel": lambda p, s, r: handle_tasks_cancel(p),
    "tasks/list": None,
    "tasks/pushNotification/set": lambda p, s, r: handle_push_notification_set(p),
    "tasks/pushNotification/get": lambda p, s, r: handle_push_notification_get(p),
    "agent/card": lambda p, s, r: handle_agent_card(s, r),
}


async def process_single_request(body: Dict[str, Any], request: Request) -> Optional[Dict[str, Any]]:
    """Process a single JSON-RPC 2.0 request."""
    if body.get("jsonrpc") != "2.0":
        return create_error_response(body.get("id"), -32600, "Invalid Request: jsonrpc must be '2.0'")

    method = body.get("method")
    params = body.get("params", {})
    request_id = body.get("id")

    if not method:
        return create_error_response(request_id, -32600, "Invalid Request: method is required")

    logger.info(f"📥 JSON-RPC request: method={method}, id={request_id}")

    try:
        app_state = request.app.state

        if method == "tasks/list":
            tasks_list = [
                {"id": t.id, "contextId": t.contextId, "status": {"state": t.status, "timestamp": t.updatedAt}}
                for t in _tasks.values()
            ]
            return create_success_response(request_id, {"tasks": tasks_list})

        handler = _METHOD_DISPATCH.get(method)
        if handler is None:
            return create_error_response(request_id, -32601, f"Method not found: {method}")

        result = await handler(params, app_state, request)
        return create_success_response(request_id, result)

    except ValueError as e:
        return create_error_response(request_id, -32602, f"Invalid params: {e}")
    except Exception as e:
        logger.exception(f"JSON-RPC error: {e}")
        return create_error_response(request_id, -32603, f"Internal error: {e}")
