"""
EnzySoil Autonomous Intelligence Engine (EAIE) — Primary Facade & Engine Coordinator
Provides unified high-level interface for chat streaming, conversation lifecycle,
declarative tool management, and task cancellations.
"""

from __future__ import annotations
import asyncio
import logging
from typing import AsyncGenerator, Dict, Any, List, Optional

from .loop import agent_loop
from .tools.registry import tool_registry
from .memory.manager import memory_manager
from .streaming import format_sse_event
from .. import db
from ..cloud_guard import (
    CloudServiceUnavailableError,
    LocalComputeBlockedError,
    get_remote_worker_url,
    is_cloud_worker_runtime,
    reject_local_model_identifier,
    stream_from_remote_worker,
)
from ..cloud_inference import _default_cloud_model

logger = logging.getLogger("enzysoil.eaie.engine")

class EAIEEngine:
    """Central facade coordinating the EnzySoil Autonomous Intelligence Engine."""

    def __init__(self):
        self.loop = agent_loop
        self.tools = tool_registry
        self.memory = memory_manager
        self._active_tasks: Dict[str, asyncio.Event] = {}

    async def stream_turn(
        self,
        conversation_id: str,
        message: str,
        model: Optional[str] = None,
        research_mode: str = "autonomous_research",
        user_preferences: Optional[Dict[str, Any]] = None
    ) -> AsyncGenerator[str, None]:
        """Stream SSE events via remote cloud worker or inside a cloud worker container."""
        chosen_model = model or _default_cloud_model()
        try:
            chosen_model = reject_local_model_identifier(chosen_model)
        except LocalComputeBlockedError as exc:
            yield format_sse_event("error", {"error_code": "LOCAL_COMPUTE_BLOCKED", "message": str(exc), "recoverable": False})
            yield format_sse_event("message_complete", {"status": "blocked", "total_tokens": 0})
            return

        if not is_cloud_worker_runtime():
            try:
                if get_remote_worker_url():
                    payload = {
                        "conversation_id": conversation_id,
                        "message": message,
                        "model": chosen_model,
                        "research_mode": research_mode,
                        "user_preferences": user_preferences,
                    }
                    async for frame in stream_from_remote_worker("/api/eaie/chat/stream", json_payload=payload):
                        yield frame
                    return
                raise CloudServiceUnavailableError(
                    "Local EAIE execution on MacBook/dev client is disabled and ENZYSOIL_REMOTE_WORKER_URL is unconfigured."
                )
            except (CloudServiceUnavailableError, LocalComputeBlockedError) as exc:
                yield format_sse_event("error", {"error_code": "CLOUD_UNAVAILABLE", "message": str(exc), "recoverable": True})
                yield format_sse_event("message_complete", {"status": "cloud_unavailable", "executed_locally": False})
                return

        cancel_event = asyncio.Event()
        self._active_tasks[conversation_id] = cancel_event
        try:
            async for sse_frame in self.loop.execute_turn_stream(
                user_message=message,
                conversation_id=conversation_id,
                model=chosen_model,
                research_mode=research_mode,
                user_preferences=user_preferences,
                cancellation_event=cancel_event
            ):
                yield sse_frame
        finally:
            self._active_tasks.pop(conversation_id, None)

    def cancel_active_turn(self, conversation_id: str) -> bool:
        """Signals active turn in conversation to abort execution immediately."""
        event = self._active_tasks.get(conversation_id)
        if event:
            event.set()
            return True
        return False

    # --- Conversation Lifecycle ---

    def create_conversation(
        self,
        conv_id: str,
        title: str = "New Scientific Consultation",
        model: Optional[str] = None,
        research_mode: str = "autonomous_research"
    ) -> Dict[str, Any]:
        selected_model = model or _default_cloud_model()
        return db.create_eaie_conversation(conv_id, title, selected_model, research_mode)

    def get_conversation(self, conv_id: str) -> Optional[Dict[str, Any]]:
        return db.get_eaie_conversation(conv_id)

    def list_conversations(self, search: Optional[str] = None, include_archived: bool = False, limit: int = 50) -> List[Dict[str, Any]]:
        return db.list_eaie_conversations(search=search, include_archived=include_archived, limit=limit)

    def update_conversation(
        self,
        conv_id: str,
        title: Optional[str] = None,
        pinned: Optional[int] = None,
        archived: Optional[int] = None,
        model: Optional[str] = None,
        research_mode: Optional[str] = None
    ) -> Optional[Dict[str, Any]]:
        return db.update_eaie_conversation(conv_id, title=title, pinned=pinned, archived=archived, model=model, research_mode=research_mode)

    def delete_conversation(self, conv_id: str) -> bool:
        return db.delete_eaie_conversation(conv_id)

    def list_messages(self, conv_id: str, limit: int = 100) -> List[Dict[str, Any]]:
        return db.list_eaie_messages(conv_id, limit=limit)

    def list_tools(self) -> List[Dict[str, Any]]:
        return self.tools.list_tools()

    def get_user_preferences(self) -> Dict[str, Any]:
        return self.memory.get_user_preferences()

    def set_user_preference(self, key: str, value: Any) -> None:
        self.memory.set_user_preference(key, value)

eaie_engine = EAIEEngine()
