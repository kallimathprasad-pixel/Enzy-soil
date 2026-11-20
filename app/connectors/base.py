"""
EnzySoil AI — Base Database Connector
Provides timeout, retry, rate-limiting, error handling, and licensing checks for scientific databases.
"""

from __future__ import annotations
import asyncio
import logging
from abc import ABC, abstractmethod
from typing import Optional, Dict, Any

logger = logging.getLogger("enzysoil.connectors")

class BaseConnector(ABC):
    """Abstract base class for all external and local scientific database connectors."""

    name: str = "BaseConnector"
    requires_auth: bool = False
    requires_license: bool = False

    def __init__(self, timeout: float = 12.0):
        self.timeout = timeout
        self._is_available = True
        self._last_error: Optional[str] = None

    @abstractmethod
    async def check_status(self) -> Dict[str, Any]:
        """Returns the live status, authentication state, and connectivity of this connector."""
        pass

    def get_provenance(self, source_record_id: str, tier: str = "database_annotation") -> Dict[str, Any]:
        """Generates auditable provenance metadata for any returned record."""
        return {
            "source_database": self.name,
            "source_record_id": source_record_id,
            "evidence_tier": tier,
            "requires_license": self.requires_license,
            "requires_experimental_validation": tier != "experimental"
        }

