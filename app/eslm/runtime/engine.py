"""
EnzySoil Language Model (ESLM) — Disabled Local Runtime Stub
===========================================================
Local GGUF / Apple Metal / Ollama / deterministic chat fallback execution has been
permanently disabled. Any attempt to invoke local model inference fails closed with
LocalComputeBlockedError.
"""

from __future__ import annotations

from pathlib import Path
from typing import AsyncGenerator, Dict, List, Optional

from ...cloud_guard import LocalComputeBlockedError, block_local_model_runtime


class ModelWeightsUnavailableError(RuntimeError):
    """Retained for import compatibility; local GGUF inference is disabled."""

    def __init__(self, variant_id: str, filename: str, expected_path: Path):
        self.variant_id = variant_id
        self.filename = filename
        self.expected_path = expected_path
        super().__init__(
            f"Local GGUF model execution for '{variant_id}' ({filename}) is disabled. "
            "Use remote Cloud AI (Vertex AI / OpenAI) instead."
        )


class BaseInferenceEngine:
    """Abstract interface for legacy inference stubs."""

    async def stream_chat(
        self,
        messages: List[Dict[str, str]],
        system_prompt: str,
        variant_id: str = "disabled",
        temperature: float = 0.2,
        max_tokens: int = 1500,
    ) -> AsyncGenerator[str, None]:
        raise NotImplementedError
        yield ""  # pragma: no cover

    async def generate_response(
        self,
        messages: List[Dict[str, str]],
        system_prompt: str,
        variant_id: str = "disabled",
        temperature: float = 0.2,
        max_tokens: int = 1500,
    ) -> str:
        collected: List[str] = []
        async for chunk in self.stream_chat(messages, system_prompt, variant_id, temperature, max_tokens):
            collected.append(chunk)
        return "".join(collected)


class DeterministicScientificEngine(BaseInferenceEngine):
    """Permanently disabled as an LLM/cloud fallback in Cloud-Only mode."""

    async def stream_chat(
        self,
        messages: List[Dict[str, str]],
        system_prompt: str,
        variant_id: str = "disabled",
        temperature: float = 0.2,
        max_tokens: int = 1500,
    ) -> AsyncGenerator[str, None]:
        block_local_model_runtime("DeterministicScientificEngine (local rule-based LLM fallback)")
        if False:  # pragma: no cover
            yield ""


class LocalMetalEngine(BaseInferenceEngine):
    """Permanently disabled Apple Metal / llama.cpp GGUF stub."""

    def __init__(self, models_dir: Optional[Path] = None):
        self.models_dir = models_dir or (Path(__file__).resolve().parent.parent.parent.parent / "models" / "eslm")
        self._loaded_model_id: Optional[str] = None
        self._llm_instance = None

    def is_weights_installed(self, variant_id: str) -> bool:
        return False

    async def stream_chat(
        self,
        messages: List[Dict[str, str]],
        system_prompt: str,
        variant_id: str = "disabled",
        temperature: float = 0.2,
        max_tokens: int = 1500,
    ) -> AsyncGenerator[str, None]:
        block_local_model_runtime("LocalMetalEngine (Apple Metal / llama_cpp)")
        if False:  # pragma: no cover
            yield ""


class ESLMInferenceEngine(BaseInferenceEngine):
    """Fail-closed stub blocking all local/offline ESLM execution."""

    def __init__(self):
        self.metal_engine = LocalMetalEngine()
        self.deterministic_engine = DeterministicScientificEngine()

    async def stream_chat(
        self,
        messages: List[Dict[str, str]],
        system_prompt: str,
        variant_id: str = "disabled",
        temperature: float = 0.2,
        max_tokens: int = 1500,
    ) -> AsyncGenerator[str, None]:
        block_local_model_runtime(f"ESLMInferenceEngine ({variant_id})")
        if False:  # pragma: no cover
            yield ""


eslm_inference_engine = ESLMInferenceEngine()

__all__ = [
    "BaseInferenceEngine",
    "DeterministicScientificEngine",
    "LocalComputeBlockedError",
    "LocalMetalEngine",
    "ESLMInferenceEngine",
    "ModelWeightsUnavailableError",
    "eslm_inference_engine",
]
