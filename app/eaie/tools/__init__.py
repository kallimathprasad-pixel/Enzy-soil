"""
EAIE Tools Subpackage
Provides tool registry and scientific tool declarations.
"""

from .registry import ToolDefinition, ToolRegistry, tool_registry
# Import scientific_tools to register all 16 tools into tool_registry
from . import scientific_tools

__all__ = ["ToolDefinition", "ToolRegistry", "tool_registry"]
