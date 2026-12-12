"""
EnzySoil AI — Cloud-Only LLM Inference Client
==============================================
Executes text/JSON reasoning exclusively through remote cloud AI APIs:
  - Google Gemini Developer / Vertex AI REST API
  - OpenAI Chat Completions API
  - Anthropic Messages API

Strictly forbids local GGUF/Metal/CUDA models, local Ollama/vLLM endpoints,
and silent rule-based or deterministic fallbacks.
"""

from __future__ import annotations

import json
import logging
import os
from typing import Any, AsyncGenerator, Dict, List, Optional

import httpx

from .cloud_guard import (
    CloudServiceUnavailableError,
    LocalComputeBlockedError,
    reject_local_model_identifier,
    validate_remote_url,
)

logger = logging.getLogger("enzysoil.cloud_inference")


def _default_cloud_model() -> str:
    explicit = os.getenv("ENZYSOIL_CLOUD_MODEL", "").strip() or os.getenv("LLM_MODEL", "").strip()
    if explicit:
        return reject_local_model_identifier(explicit)
    if os.getenv("GEMINI_API_KEY", "").strip() or os.getenv("VERTEX_AI_PROJECT", "").strip() or os.getenv("GOOGLE_CLOUD_PROJECT", "").strip():
        return os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip()
    if os.getenv("OPENAI_API_KEY", "").strip():
        raw_openai = os.getenv("OPENAI_MODEL", "gpt-4.1-mini").strip()
        return reject_local_model_identifier(raw_openai)
    if os.getenv("ANTHROPIC_API_KEY", "").strip():
        return os.getenv("ANTHROPIC_MODEL", "claude-3-5-sonnet-latest").strip()
    return "gemini-2.5-flash"


class CloudInferenceClient:
    """Stateless cloud LLM router supporting Vertex AI / Gemini, OpenAI, and Anthropic."""

    def resolve_provider(self, model: Optional[str] = None) -> tuple[str, str]:
        """Resolve (provider_name, validated_cloud_model) or raise CloudServiceUnavailableError."""
        chosen_model = reject_local_model_identifier(model or _default_cloud_model())
        model_lower = chosen_model.lower()

        preferred = os.getenv("CLOUD_LLM_PROVIDER", "auto").strip().lower()
        openai_key = os.getenv("OPENAI_API_KEY", "").strip()
        gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
        vertex_project = (
            os.getenv("VERTEX_AI_PROJECT", "").strip()
            or os.getenv("GOOGLE_CLOUD_PROJECT", "").strip()
        )
        vertex_token = os.getenv("VERTEX_AI_ACCESS_TOKEN", "").strip()
        anthropic_key = os.getenv("ANTHROPIC_API_KEY", "").strip()

        # Route based on explicit model family or provider preference
        if (preferred in ("vertex_ai", "vertex", "gemini") or "gemini" in model_lower):
            if vertex_project and (vertex_token or self._has_google_auth()):
                return "vertex_ai", chosen_model
            if gemini_key:
                return "gemini", chosen_model

        if (preferred == "openai" or model_lower.startswith(("gpt-", "o1", "o3", "o4"))) and openai_key:
            return "openai", chosen_model

        if (preferred == "anthropic" or "claude" in model_lower) and anthropic_key:
            return "anthropic", chosen_model

        # Fallback across OTHER configured cloud APIs (never local) if default matches missing key
        if preferred == "auto":
            if vertex_project and (vertex_token or self._has_google_auth()):
                return "vertex_ai", os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip()
            if gemini_key:
                return "gemini", os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip()
            if openai_key:
                m = reject_local_model_identifier(os.getenv("OPENAI_MODEL", "gpt-4.1-mini").strip())
                return "openai", m
            if anthropic_key:
                return "anthropic", os.getenv("ANTHROPIC_MODEL", "claude-3-5-sonnet-latest").strip()

        raise CloudServiceUnavailableError(
            "No configured cloud LLM API credentials found. Set VERTEX_AI_PROJECT, GEMINI_API_KEY, "
            "OPENAI_API_KEY, or ANTHROPIC_API_KEY. Cloud-to-local fallback is disabled."
        )

    @staticmethod
    def _has_google_auth() -> bool:
        try:
            import google.auth  # type: ignore
            return google.auth is not None
        except ImportError:
            return False

    @staticmethod
    def _get_vertex_token() -> str:
        explicit = os.getenv("VERTEX_AI_ACCESS_TOKEN", "").strip()
        if explicit:
            return explicit
        try:
            import google.auth  # type: ignore
            import google.auth.transport.requests  # type: ignore

            creds, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])
            creds.refresh(google.auth.transport.requests.Request())
            if creds.token:
                return creds.token
        except Exception as exc:
            raise CloudServiceUnavailableError(f"Failed to acquire GCP Vertex AI credentials: {exc}") from exc
        raise CloudServiceUnavailableError("GCP Vertex AI access token unavailable.")

    async def complete_text(
        self,
        *,
        messages: List[Dict[str, str]],
        system_prompt: str = "",
        model: Optional[str] = None,
        temperature: float = 0.2,
        max_tokens: int = 1200,
        response_json: bool = False,
        timeout: float = 45.0,
    ) -> Dict[str, Any]:
        """Execute a cloud completion request and return text + provider metadata."""
        provider, resolved_model = self.resolve_provider(model)

        if provider == "openai":
            return await self._call_openai(
                model=resolved_model,
                messages=messages,
                system_prompt=system_prompt,
                temperature=temperature,
                max_tokens=max_tokens,
                response_json=response_json,
                timeout=timeout,
            )
        if provider in ("gemini", "vertex_ai"):
            return await self._call_gemini_or_vertex(
                provider=provider,
                model=resolved_model,
                messages=messages,
                system_prompt=system_prompt,
                temperature=temperature,
                max_tokens=max_tokens,
                response_json=response_json,
                timeout=timeout,
            )
        if provider == "anthropic":
            return await self._call_anthropic(
                model=resolved_model,
                messages=messages,
                system_prompt=system_prompt,
                temperature=temperature,
                max_tokens=max_tokens,
                timeout=timeout,
            )
        raise CloudServiceUnavailableError(f"Unsupported cloud provider: {provider}")

    async def stream_chat(
        self,
        *,
        messages: List[Dict[str, str]],
        system_prompt: str = "",
        model: Optional[str] = None,
        temperature: float = 0.2,
        max_tokens: int = 1500,
    ) -> AsyncGenerator[str, None]:
        """Yield streamed response chunks from the configured cloud provider."""
        provider, resolved_model = self.resolve_provider(model)
        if provider == "openai":
            base_url = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1").strip()
            base_url = validate_remote_url(base_url, label="OPENAI_BASE_URL", require_https=True)
            api_key = os.getenv("OPENAI_API_KEY", "").strip()
            full_msgs = ([{"role": "system", "content": system_prompt}] if system_prompt else []) + messages
            payload = {
                "model": resolved_model,
                "messages": full_msgs,
                "temperature": temperature,
                "max_tokens": max_tokens,
                "stream": True,
            }
            try:
                async with httpx.AsyncClient(timeout=90.0) as client:
                    async with client.stream(
                        "POST",
                        f"{base_url}/chat/completions",
                        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                        json=payload,
                    ) as resp:
                        if resp.status_code >= 400:
                            err_body = (await resp.aread()).decode("utf-8", errors="replace")[:300]
                            raise CloudServiceUnavailableError(
                                f"OpenAI streaming failed with HTTP {resp.status_code}: {err_body}"
                            )
                        async for line in resp.aiter_lines():
                            if not line or not line.startswith("data: "):
                                continue
                            data_str = line[6:].strip()
                            if data_str == "[DONE]":
                                break
                            try:
                                parsed = json.loads(data_str)
                                delta = parsed["choices"][0].get("delta", {}).get("content")
                                if delta:
                                    yield delta
                            except (ValueError, KeyError, IndexError):
                                continue
                return
            except httpx.RequestError as exc:
                raise CloudServiceUnavailableError(f"OpenAI streaming request failed: {exc}") from exc

        result = await self.complete_text(
            messages=messages,
            system_prompt=system_prompt,
            model=resolved_model,
            temperature=temperature,
            max_tokens=max_tokens,
            response_json=False,
        )
        content = result.get("text") or ""
        if content:
            yield content

    async def _call_openai(
        self,
        *,
        model: str,
        messages: List[Dict[str, str]],
        system_prompt: str,
        temperature: float,
        max_tokens: int,
        response_json: bool,
        timeout: float,
    ) -> Dict[str, Any]:
        api_key = os.getenv("OPENAI_API_KEY", "").strip()
        if not api_key:
            raise CloudServiceUnavailableError("OPENAI_API_KEY is not configured.")
        base_url = validate_remote_url(
            os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1").strip(),
            label="OPENAI_BASE_URL",
            require_https=True,
        )
        full_msgs = ([{"role": "system", "content": system_prompt}] if system_prompt else []) + messages
        payload: Dict[str, Any] = {
            "model": model,
            "messages": full_msgs,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if response_json:
            payload["response_format"] = {"type": "json_object"}

        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                resp = await client.post(
                    f"{base_url}/chat/completions",
                    headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                    json=payload,
                )
        except httpx.RequestError as exc:
            raise CloudServiceUnavailableError(f"OpenAI cloud request failed: {exc}") from exc

        if resp.status_code >= 400:
            raise CloudServiceUnavailableError(
                f"OpenAI API returned HTTP {resp.status_code}: {resp.text[:300]}"
            )

        data = resp.json()
        text = data["choices"][0]["message"].get("content") or ""
        return {
            "provider": "openai",
            "model": model,
            "text": text,
            "usage": data.get("usage", {}),
        }

    async def _call_gemini_or_vertex(
        self,
        *,
        provider: str,
        model: str,
        messages: List[Dict[str, str]],
        system_prompt: str,
        temperature: float,
        max_tokens: int,
        response_json: bool,
        timeout: float,
    ) -> Dict[str, Any]:
        contents = [
            {
                "role": "model" if m.get("role") == "assistant" else "user",
                "parts": [{"text": str(m.get("content", ""))}],
            }
            for m in messages
        ]
        gen_cfg: Dict[str, Any] = {
            "temperature": temperature,
            "maxOutputTokens": max_tokens,
        }
        if response_json:
            gen_cfg["responseMimeType"] = "application/json"

        payload: Dict[str, Any] = {"contents": contents, "generationConfig": gen_cfg}
        if system_prompt:
            payload["systemInstruction"] = {"parts": [{"text": system_prompt}]}

        headers: Dict[str, str] = {"Content-Type": "application/json"}
        if provider == "vertex_ai":
            project = (
                os.getenv("VERTEX_AI_PROJECT", "").strip()
                or os.getenv("GOOGLE_CLOUD_PROJECT", "").strip()
            )
            location = os.getenv("VERTEX_AI_LOCATION", "us-central1").strip()
            token = self._get_vertex_token()
            headers["Authorization"] = f"Bearer {token}"
            url = (
                f"https://{location}-aiplatform.googleapis.com/v1/projects/{project}/"
                f"locations/{location}/publishers/google/models/{model}:generateContent"
            )
        else:
            api_key = os.getenv("GEMINI_API_KEY", "").strip()
            if not api_key:
                raise CloudServiceUnavailableError("GEMINI_API_KEY is not configured.")
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
            headers["x-goog-api-key"] = api_key

        validate_remote_url(url, label=f"{provider} endpoint", require_https=True)
        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                resp = await client.post(url, headers=headers, json=payload)
        except httpx.RequestError as exc:
            raise CloudServiceUnavailableError(f"{provider} cloud request failed: {exc}") from exc

        if resp.status_code >= 400:
            raise CloudServiceUnavailableError(
                f"{provider} API returned HTTP {resp.status_code}: {resp.text[:300]}"
            )

        data = resp.json()
        candidates = data.get("candidates") or []
        if not candidates:
            raise CloudServiceUnavailableError(f"{provider} API returned no response candidates.")
        parts = candidates[0].get("content", {}).get("parts", [])
        text = "".join(str(p.get("text", "")) for p in parts)
        return {
            "provider": provider,
            "model": model,
            "text": text,
            "usage": data.get("usageMetadata", {}),
        }

    async def _call_anthropic(
        self,
        *,
        model: str,
        messages: List[Dict[str, str]],
        system_prompt: str,
        temperature: float,
        max_tokens: int,
        timeout: float,
    ) -> Dict[str, Any]:
        api_key = os.getenv("ANTHROPIC_API_KEY", "").strip()
        if not api_key:
            raise CloudServiceUnavailableError("ANTHROPIC_API_KEY is not configured.")
        url = "https://api.anthropic.com/v1/messages"
        payload: Dict[str, Any] = {
            "model": model,
            "messages": [{"role": m.get("role", "user"), "content": m.get("content", "")} for m in messages],
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if system_prompt:
            payload["system"] = system_prompt

        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                resp = await client.post(
                    url,
                    headers={
                        "x-api-key": api_key,
                        "anthropic-version": "2023-06-01",
                        "Content-Type": "application/json",
                    },
                    json=payload,
                )
        except httpx.RequestError as exc:
            raise CloudServiceUnavailableError(f"Anthropic cloud request failed: {exc}") from exc

        if resp.status_code >= 400:
            raise CloudServiceUnavailableError(
                f"Anthropic API returned HTTP {resp.status_code}: {resp.text[:300]}"
            )

        data = resp.json()
        blocks = data.get("content") or []
        text = "".join(str(b.get("text", "")) for b in blocks if b.get("type") == "text")
        return {
            "provider": "anthropic",
            "model": model,
            "text": text,
            "usage": data.get("usage", {}),
        }


cloud_inference_client = CloudInferenceClient()
