"""
EnzySoil Autonomous Intelligence Engine (EAIE) — Multi-Memory Management Layer
Coordinates active conversation context, long-term user preferences, and
persistent cross-session scientific research memory.
"""

from __future__ import annotations
import logging
from typing import Dict, Any, List, Optional
from ... import db

logger = logging.getLogger("enzysoil.eaie.memory.manager")

class MemoryManager:
    """Orchestrates the 3-tier memory model: Conversation, User Preferences, Scientific Research."""

    def get_conversation_context(self, conversation_id: str, limit: int = 15) -> List[Dict[str, Any]]:
        """Retrieves recent multi-turn message history with token-budgeted sliding window."""
        return db.list_eaie_messages(conversation_id, limit=limit)

    def append_message(
        self,
        conversation_id: str,
        message_id: str,
        role: str,
        content: str,
        metadata: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Saves a message to the active conversation history."""
        return db.save_eaie_message(message_id, conversation_id, role, content, metadata)

    def record_tool_execution(
        self,
        exec_id: str,
        conversation_id: str,
        message_id: str,
        tool_name: str,
        input_data: Dict[str, Any],
        output_data: Dict[str, Any],
        status: str,
        duration_ms: int
    ) -> Dict[str, Any]:
        """Persists tool execution traces for full auditability and citation tracking."""
        return db.save_eaie_tool_execution(
            exec_id=exec_id,
            conversation_id=conversation_id,
            message_id=message_id,
            tool_name=tool_name,
            input_data=input_data,
            output_data=output_data,
            status=status,
            duration_ms=duration_ms
        )

    def get_user_preferences(self) -> Dict[str, Any]:
        """Retrieves persistent user engineering preferences (e.g. default host chassis)."""
        defaults = {
            "default_host": "Pseudomonas putida",
            "temperature_c": 25.0,
            "ph": 7.0,
            "assembly_method": "BioBrick (EcoRI/PstI)",
            "promoter": "Ptac",
            "response_style": "rigorous_scientific"
        }
        stored = db.list_eaie_user_preferences()
        defaults.update(stored)
        return defaults

    def set_user_preference(self, key: str, value: Any) -> None:
        db.set_eaie_user_preference(key, value)

    def store_scientific_memory(
        self,
        mem_id: str,
        category: str,
        subject_key: str,
        content: Dict[str, Any],
        source: str = "literature_and_tools",
        confidence: float = 1.0
    ) -> Dict[str, Any]:
        """Saves an extracted scientific fact, candidate score, or pathway insight to cross-session memory."""
        return db.save_eaie_scientific_memory(
            mem_id=mem_id,
            category=category,
            subject_key=subject_key,
            content=content,
            source=source,
            confidence_score=confidence
        )

    def retrieve_relevant_memories(self, query: str, limit: int = 5) -> List[Dict[str, Any]]:
        """Finds prior computational experiments or literature records relevant to the current query."""
        return db.search_eaie_scientific_memories(query, limit=limit)

memory_manager = MemoryManager()
