"""
EnzySoil AI — Cloud-Only Multi-Provider AI Foundation Layer
===========================================================
Manages remote cloud LLM connectivity across Google Vertex AI / Gemini,
OpenAI, and Anthropic.

Strict Zero-Fallback Policy:
Never executes local GGUF/Metal/Ollama inference and NEVER silently falls back
to rule-based / deterministic generators when cloud credentials are absent or fail.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
from typing import Any, Dict

from app.cloud_guard import (
    CloudServiceUnavailableError,
    reject_local_model_identifier,
    validate_remote_url,
)
from app.cloud_inference import cloud_inference_client

logger = logging.getLogger("enzysoil.staging.provider")


def _run_async(coro):
    """Run an async cloud call from synchronous agent code without local worker threads."""
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)
    raise CloudServiceUnavailableError(
        "Synchronous StagingAIProvider call invoked inside active async event loop; use async endpoint or remote worker."
    )


class StagingAIProvider:
    """
    Cloud-only AI provider abstraction for staging engine agents.
    Fails closed when cloud APIs are unconfigured or unavailable.
    """

    def __init__(self):
        self.openai_key = os.environ.get("OPENAI_API_KEY", "").strip()
        self.gemini_key = os.environ.get("GEMINI_API_KEY", "").strip()
        self.vertex_project = (
            os.environ.get("VERTEX_AI_PROJECT", "").strip()
            or os.environ.get("GOOGLE_CLOUD_PROJECT", "").strip()
        )
        self.anthropic_key = os.environ.get("ANTHROPIC_API_KEY", "").strip()

        raw_model = (
            os.environ.get("ENZYSOIL_CLOUD_MODEL", "").strip()
            or os.environ.get("OPENAI_MODEL", "").strip()
            or os.environ.get("GEMINI_MODEL", "gemini-2.5-flash").strip()
        )
        self.model_name = reject_local_model_identifier(raw_model)

        try:
            provider, resolved_model = cloud_inference_client.resolve_provider(self.model_name)
            self.provider_type = provider
            self.model_name = resolved_model
            self.llm_available = True
        except CloudServiceUnavailableError:
            self.provider_type = "cloud_unavailable"
            self.llm_available = False

        if self.openai_key and os.environ.get("OPENAI_BASE_URL", "").strip():
            validate_remote_url(os.environ["OPENAI_BASE_URL"], label="OPENAI_BASE_URL", require_https=True)

    def get_provider_metadata(self) -> Dict[str, Any]:
        return {
            "provider_type": self.provider_type,
            "llm_available": self.llm_available,
            "configured_model": self.model_name if self.llm_available else "none",
            "is_rule_based_fallback": False,
            "local_fallback_disabled": True,
            "transparency_notice": (
                f"Operating with live remote cloud LLM ({self.provider_type}:{self.model_name})."
                if self.llm_available
                else "Cloud LLM credentials unavailable. Local and rule-based fallbacks are disabled."
            ),
        }

    def generate_json_reasoning(
        self,
        system_prompt: str,
        user_prompt: str,
        fallback_data_generator=None,
    ) -> Dict[str, Any]:
        """
        Execute structured JSON reasoning strictly via remote Cloud AI APIs.
        Never executes fallback_data_generator or local models.
        """
        if not self.llm_available:
            raise CloudServiceUnavailableError(
                "Cloud LLM unavailable in StagingAIProvider; local/rule-based fallback is permanently disabled."
            )

        res = _run_async(
            cloud_inference_client.complete_text(
                system_prompt=system_prompt,
                messages=[{"role": "user", "content": user_prompt}],
                model=self.model_name,
                temperature=0.2,
                response_json=True,
            )
        )
        raw_text = (res.get("text") or "").strip()
        try:
            parsed = json.loads(raw_text)
        except ValueError as exc:
            raise CloudServiceUnavailableError(f"Cloud LLM returned invalid JSON: {exc}") from exc
        if not isinstance(parsed, dict):
            raise CloudServiceUnavailableError("Cloud LLM response must be a JSON object.")

        parsed["_ai_provider"] = self.get_provider_metadata()
        return parsed
