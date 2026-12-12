from __future__ import annotations

import asyncio
import json
import logging
import os
from typing import Any, Dict, Optional, Protocol

from app.cloud_guard import (
    CloudServiceUnavailableError,
    block_local_model_runtime,
    reject_local_model_identifier,
    validate_remote_url,
)
from app.cloud_inference import cloud_inference_client

logger = logging.getLogger("enzysoil.intelligence.providers")


class ModelProvider(Protocol):
    @property
    def mode(self) -> str: ...

    def generate_json(self, *, system_prompt: str, user_payload: dict[str, Any]) -> dict[str, Any]: ...


class RuleBasedProvider:
    """
    Deprecated placeholder retained only for import compatibility.
    Calling generate_json fails closed because local/rule-based LLM fallback is disabled.
    """

    mode = "disabled_rule_based_fallback"

    def generate_json(self, *, system_prompt: str, user_payload: dict[str, Any]) -> dict[str, Any]:
        block_local_model_runtime("enzysoil_intelligence.RuleBasedProvider")


class _BaseCloudJsonProvider:
    mode = "cloud_llm"

    def __init__(self, model: str, temperature: float = 0.2):
        self.model = reject_local_model_identifier(model)
        self.temperature = temperature
        self.total_prompt_tokens: int = 0
        self.total_completion_tokens: int = 0

    def generate_json(self, *, system_prompt: str, user_payload: dict[str, Any]) -> dict[str, Any]:
        augmented_system_prompt = (
            f"{system_prompt}\n\n"
            "CRITICAL SCIENTIFIC SAFETY RULES:\n"
            "1. Output MUST be valid, parsable JSON without markdown backticks or commentary.\n"
            "2. Distinguish experimentally validated facts from computational hypotheses.\n"
            "3. NEVER fabricate protein sequences, PDB structures, or literature citations.\n"
            "4. If experimental evidence is absent, state 'evidence_tier': 'ai_generated_hypothesis'."
        )
        payload_str = json.dumps(user_payload, ensure_ascii=False)

        async def _call():
            return await cloud_inference_client.complete_text(
                system_prompt=augmented_system_prompt,
                messages=[{"role": "user", "content": payload_str}],
                model=self.model,
                temperature=self.temperature,
                response_json=True,
                timeout=45.0,
            )

        try:
            asyncio.get_running_loop()
            raise CloudServiceUnavailableError(
                "Synchronous ModelProvider.generate_json called inside active async loop; "
                "use async cloud endpoint instead."
            )
        except RuntimeError:
            res = asyncio.run(_call())

        usage = res.get("usage") or {}
        self.total_prompt_tokens += int(usage.get("prompt_tokens") or usage.get("promptTokenCount") or 0)
        self.total_completion_tokens += int(usage.get("completion_tokens") or usage.get("candidatesTokenCount") or 0)

        content = (res.get("text") or "{}").strip()
        try:
            parsed = json.loads(content)
        except ValueError as exc:
            raise CloudServiceUnavailableError(f"Cloud LLM returned non-JSON payload: {exc}") from exc
        if not isinstance(parsed, dict):
            raise CloudServiceUnavailableError("Cloud model response must be a JSON dictionary.")
        return parsed

    def get_telemetry(self) -> Dict[str, Any]:
        return {
            "model": self.model,
            "mode": self.mode,
            "total_prompt_tokens": self.total_prompt_tokens,
            "total_completion_tokens": self.total_completion_tokens,
            "total_tokens": self.total_prompt_tokens + self.total_completion_tokens,
        }


class OpenAIChatProvider(_BaseCloudJsonProvider):
    """Cloud LLM adapter for OpenAI chat models."""

    mode = "openai_chat"

    def __init__(self, model: Optional[str] = None, temperature: float = 0.2, max_retries: int = 3):
        api_key = os.getenv("OPENAI_API_KEY", "").strip()
        if not api_key:
            raise CloudServiceUnavailableError("OPENAI_API_KEY is not configured.")
        if os.getenv("OPENAI_BASE_URL", "").strip():
            validate_remote_url(os.getenv("OPENAI_BASE_URL", ""), label="OPENAI_BASE_URL", require_https=True)
        resolved = model or os.getenv("ENZYSOIL_LLM_MODEL") or os.getenv("OPENAI_MODEL") or "gpt-4o-mini"
        super().__init__(model=resolved, temperature=temperature)
        self.max_retries = max_retries


class VertexAIChatProvider(_BaseCloudJsonProvider):
    """Cloud LLM adapter for Google Vertex AI / Gemini models."""

    mode = "vertex_ai_gemini"

    def __init__(self, model: Optional[str] = None, temperature: float = 0.2):
        has_gemini = bool(os.getenv("GEMINI_API_KEY", "").strip())
        has_vertex = bool(os.getenv("VERTEX_AI_PROJECT", "").strip() or os.getenv("GOOGLE_CLOUD_PROJECT", "").strip())
        if not (has_gemini or has_vertex):
            raise CloudServiceUnavailableError(
                "Neither VERTEX_AI_PROJECT nor GEMINI_API_KEY is configured."
            )
        resolved = model or os.getenv("GEMINI_MODEL") or "gemini-2.5-flash"
        super().__init__(model=resolved, temperature=temperature)


def provider_from_environment() -> ModelProvider:
    """
    Resolve configured cloud LLM provider.
    Fails closed with CloudServiceUnavailableError if no cloud API key/project is configured.
    """
    provider_name, model_name = cloud_inference_client.resolve_provider()
    if provider_name in ("vertex_ai", "gemini"):
        return VertexAIChatProvider(model=model_name)
    if provider_name == "openai":
        return OpenAIChatProvider(model=model_name)
    return _BaseCloudJsonProvider(model=model_name)
