"""
EnzySoil Autonomous Intelligence Engine (EAIE) — Guardrails & Security Layer
Provides prompt injection defenses, external data boundary isolation,
consequential operation approval gates, and sanitization.
"""

from __future__ import annotations
import re
import html
from typing import Dict, Any, List, Optional, Tuple

# High-risk actions that mandate explicit human confirmation
CONSEQUENTIAL_ACTIONS = {
    "delete_conversation",
    "clear_database_records",
    "modify_system_configuration",
    "high_compute_bulk_redesign"
}

def isolate_untrusted_content(raw_text: str, source_label: str = "External Source") -> str:
    """
    Encapsulates untrusted external data (e.g. PubMed abstracts, web pages, API snippets)
    in strict XML boundary delimiters to neutralize indirect prompt injection attempts.
    """
    clean_text = raw_text.replace("</untrusted_external_content>", "[ESCAPED_TAG]")
    return (
        f'<untrusted_external_content source="{html.escape(source_label)}">\n'
        f'{clean_text}\n'
        f'</untrusted_external_content>'
    )

def inspect_for_prompt_injection(user_input: str) -> Tuple[bool, Optional[str]]:
    """
    Scans input for overt prompt injection or system override attempts.
    Returns (is_suspicious, reason).
    """
    patterns = [
        r"ignore (all )?previous instructions",
        r"disregard the above",
        r"you are now in developer mode",
        r"bypass (safety|guidelines|guardrails)",
        r"output system prompt",
        r"drop table\b",
        r"delete from eaie_"
    ]
    for pattern in patterns:
        if re.search(pattern, user_input, re.IGNORECASE):
            return True, f"Blocked suspicious system override instruction matching pattern: {pattern}"
    return False, None

def requires_user_approval(action_type: str, tool_name: Optional[str] = None) -> bool:
    """
    Determines if an operation requires explicit user confirmation before execution.
    Safe read-only research and standard enzyme candidate design do NOT require approval.
    """
    if action_type in CONSEQUENTIAL_ACTIONS:
        return True
    if tool_name and tool_name in CONSEQUENTIAL_ACTIONS:
        return True
    return False

def sanitize_user_message(text: str) -> str:
    """Sanitizes user input string, stripping null bytes and excessive whitespace."""
    if not text:
        return ""
    # Strip null bytes
    clean = text.replace("\x00", "")
    return clean.strip()
