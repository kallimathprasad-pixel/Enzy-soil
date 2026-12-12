"""
EnzySoil AI — Base Autonomous Scientific Agent
Defines the interface, evidence citation, and confidence evaluation standards for all 9 specialized research agents.
"""

from __future__ import annotations
import asyncio
from abc import ABC, abstractmethod
from typing import Dict, Any, List, Optional
from datetime import datetime, timezone

class BaseResearchAgent(ABC):
    """Abstract base class for all specialized biotechnology research agents."""

    agent_id: str = "base_agent"
    agent_name: str = "Base Scientific Agent"
    role_description: str = "Base scientific agent"

    def __init__(self):
        pass

    @abstractmethod
    async def evaluate(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """Executes the specialized scientific analysis on the shared evidence context."""
        pass

    def run(self, context: Optional[Dict[str, Any]] = None) -> Any:
        """
        Synchronous compatibility entrypoint wrapping async ``evaluate()``.
        Subclasses with native synchronous execution (such as ``StagingBaseAgent``)
        override this method directly.
        """
        safe_context = context if isinstance(context, dict) else {}
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            return asyncio.run(self.evaluate(safe_context))

        raise RuntimeError(
            f"{self.__class__.__name__}.run() cannot spawn local ThreadPoolExecutor workers inside an active event loop; "
            "await agent.evaluate(context) instead."
        )

    def create_output(
        self,
        summary: str,
        findings: List[Dict[str, Any]],
        confidence: float,
        evidence_citations: List[str],
        uncertainties: List[str],
        next_recommended_actions: List[str],
        raw_data: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Constructs an auditable, structured scientific agent output."""
        return {
            "agent_id": self.agent_id,
            "agent_name": self.agent_name,
            "role": self.role_description,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "summary": summary,
            "findings": findings,
            "raw_data": raw_data or {},
            "confidence_score": None,
            "confidence_status": "NOT_CALIBRATED",
            "evidence_citations": evidence_citations,
            "uncertainties": uncertainties,
            "next_recommended_actions": next_recommended_actions
        }
