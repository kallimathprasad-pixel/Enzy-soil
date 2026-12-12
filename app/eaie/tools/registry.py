"""
EnzySoil Autonomous Intelligence Engine (EAIE) — Central Scientific Tool Registry
Provides declarative tool registration, input validation, execution timeouts,
risk-level classification, and structured error handling.
"""

from __future__ import annotations
import asyncio
import inspect
import logging
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Dict, Any, List, Optional, Callable, Awaitable

logger = logging.getLogger("enzysoil.eaie.tools.registry")

CLOUD_ONLY_COMPUTE_TOOLS = frozenset({
    "de_novo_enzyme_designer",
    "evaluate_point_mutations",
    "codon_optimize_gene",
    "scientific_claim_verifier",
})

@dataclass
class ToolDefinition:
    name: str
    description: str
    parameters_schema: Dict[str, Any]
    output_schema: Dict[str, Any]
    risk_level: str = "SAFE"  # SAFE, MEDIUM, HIGH
    timeout_seconds: float = 20.0
    requires_approval: bool = False
    handler: Callable[..., Any] = field(default=lambda: None)

class ToolRegistry:
    """Central registry and execution manager for EAIE scientific tools."""

    def __init__(self):
        self._tools: Dict[str, ToolDefinition] = {}

    def register(self, tool: ToolDefinition) -> None:
        """Registers a declarative tool in the registry."""
        self._tools[tool.name] = tool
        logger.debug("Registered EAIE tool: %s (%s)", tool.name, tool.risk_level)

    def get_tool(self, name: str) -> Optional[ToolDefinition]:
        return self._tools.get(name)

    def list_tools(self) -> List[Dict[str, Any]]:
        """Returns catalog of all registered tools with schemas and risk tiers."""
        return [
            {
                "name": t.name,
                "description": t.description,
                "parameters_schema": t.parameters_schema,
                "output_schema": t.output_schema,
                "risk_level": t.risk_level,
                "timeout_seconds": t.timeout_seconds,
                "requires_approval": t.requires_approval
            }
            for t in self._tools.values()
        ]

    async def execute_tool(
        self,
        tool_name: str,
        input_args: Dict[str, Any],
        context: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Executes a registered tool within a strict timeout, records duration,
        and captures structured errors without crashing the execution loop.
        """
        tool = self._tools.get(tool_name)
        if not tool:
            return {
                "status": "error",
                "error_code": "TOOL_NOT_FOUND",
                "error": f"Tool '{tool_name}' is not registered in the scientific tool registry.",
                "duration_ms": 0,
                "timestamp": datetime.now(timezone.utc).isoformat()
            }

        if tool_name in CLOUD_ONLY_COMPUTE_TOOLS:
            from ...cloud_guard import is_cloud_worker_runtime

            if not is_cloud_worker_runtime():
                return {
                    "status": "error",
                    "error_code": "LOCAL_COMPUTE_DISABLED",
                    "error": f"Compute tool '{tool_name}' is disabled on local workstation hardware; requires remote Cloud Run / Cloud Batch worker.",
                    "executed_locally": False,
                    "duration_ms": 0,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }

        start_time = time.perf_counter()
        try:
            # Check if handler is a coroutine or normal function
            if inspect.iscoroutinefunction(tool.handler):
                result = await asyncio.wait_for(
                    tool.handler(**input_args),
                    timeout=tool.timeout_seconds
                )
            else:
                # Run sync in threadpool to avoid blocking event loop
                loop = asyncio.get_running_loop()
                result = await asyncio.wait_for(
                    loop.run_in_executor(None, lambda: tool.handler(**input_args)),
                    timeout=tool.timeout_seconds
                )

            duration_ms = int((time.perf_counter() - start_time) * 1000)
            return {
                "status": "success",
                "tool_name": tool_name,
                "data": result,
                "duration_ms": duration_ms,
                "timestamp": datetime.now(timezone.utc).isoformat()
            }

        except asyncio.TimeoutError:
            duration_ms = int((time.perf_counter() - start_time) * 1000)
            logger.warning("Tool execution timed out: %s (>%ss)", tool_name, tool.timeout_seconds)
            return {
                "status": "error",
                "error_code": "TOOL_TIMEOUT",
                "error": f"Tool '{tool_name}' exceeded timeout limit of {tool.timeout_seconds}s.",
                "duration_ms": duration_ms,
                "timestamp": datetime.now(timezone.utc).isoformat()
            }
        except TypeError as exc:
            duration_ms = int((time.perf_counter() - start_time) * 1000)
            logger.error("Tool '%s' invalid arguments: %s", tool_name, exc)
            return {
                "status": "error",
                "error_code": "INVALID_ARGUMENTS",
                "error": f"Invalid arguments passed to '{tool_name}': {str(exc)}",
                "duration_ms": duration_ms,
                "timestamp": datetime.now(timezone.utc).isoformat()
            }
        except Exception as exc:
            duration_ms = int((time.perf_counter() - start_time) * 1000)
            logger.exception("Tool '%s' execution failed: %s", tool_name, exc)
            return {
                "status": "error",
                "error_code": "EXECUTION_EXCEPTION",
                "error": f"Tool '{tool_name}' execution encountered an unexpected error: {str(exc)}",
                "duration_ms": duration_ms,
                "timestamp": datetime.now(timezone.utc).isoformat()
            }

tool_registry = ToolRegistry()
