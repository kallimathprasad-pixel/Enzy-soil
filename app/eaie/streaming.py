"""
EnzySoil Autonomous Intelligence Engine (EAIE) — Server-Sent Events (SSE) Streaming
Formats and emits real-time event stream frames for live text deltas, plan updates,
and tool execution status pills.
"""

from __future__ import annotations
import json
from typing import Dict, Any

def format_sse_event(event_type: str, data: Dict[str, Any]) -> str:
    """
    Serializes a typed event frame in compliance with the standard SSE protocol:
    event: <event_type>\n
    data: <json_string>\n\n
    """
    payload_json = json.dumps(data, ensure_ascii=False)
    return f"event: {event_type}\ndata: {payload_json}\n\n"
