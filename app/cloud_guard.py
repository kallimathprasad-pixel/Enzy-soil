"""
EnzySoil AI — Cloud-Only Execution Guard
========================================
Enforces strict separation between the lightweight local development client
(macOS MacBook) and remote cloud compute infrastructure (Google Cloud Run,
Vertex AI, Cloud Tasks, Cloud Run Jobs, Cloud Batch, Cloud SQL).

Rules enforced system-wide:
1. Local heavy AI, CPU/RAM/GPU/Metal/CUDA inference, and local worker execution
   are permanently blocked on developer workstations (`sys.platform == "darwin"`
   or non-worker hosts).
2. Loopback/local model URLs (`localhost`, `127.0.0.1`, `0.0.0.0`, `::1`,
   `*.local`, e.g. local Ollama/vLLM servers) are rejected.
3. Cloud-to-local or cloud-to-rule-based fallbacks are strictly forbidden:
   unavailable cloud services must either queue for remote dispatch or fail
   explicitly with CloudServiceUnavailableError / HTTP 503.
"""

from __future__ import annotations

import logging
import os
import sys
from typing import Any, AsyncGenerator, Dict, Optional
from urllib.parse import urlparse

import httpx
from fastapi import HTTPException

logger = logging.getLogger("enzysoil.cloud_guard")

LOCAL_HOSTNAMES = frozenset({"localhost", "127.0.0.1", "0.0.0.0", "::1", "[::1]"})

DISALLOWED_LOCAL_MODEL_IDS = frozenset({
    "eslm",
    "eslm-1.5b",
    "eslm-3b",
    "eslm-offline",
    "deterministic",
    "deterministic-scientific-engine",
    "rule_based_fallback",
    "rule-based-fallback",
    "llama_cpp",
    "llama.cpp",
    "mlx",
    "ollama",
})


class LocalComputeBlockedError(RuntimeError):
    """Raised whenever code attempts local model inference, OS hardware probing, or local heavy compute."""


class CloudServiceUnavailableError(RuntimeError):
    """Raised when required cloud inference, worker, or storage infrastructure is unconfigured or unreachable."""


def validate_remote_url(raw_url: str, *, label: str = "endpoint", require_https: bool = False) -> str:
    """Validate that a configured service URL points strictly to a remote host, never localhost/Ollama."""
    cleaned = (raw_url or "").strip().rstrip("/")
    if not cleaned:
        raise CloudServiceUnavailableError(f"Remote {label} URL is empty or unconfigured.")

    parsed = urlparse(cleaned)
    scheme = (parsed.scheme or "").lower()
    if scheme not in ("https", "http"):
        raise LocalComputeBlockedError(
            f"Unsupported URL scheme '{scheme or 'missing'}' for {label}; only remote http(s) endpoints are permitted."
        )
    if require_https and scheme != "https":
        raise CloudServiceUnavailableError(f"Remote {label} must use HTTPS in cloud mode.")

    hostname = (parsed.hostname or "").strip().lower()
    if not hostname:
        raise CloudServiceUnavailableError(f"Invalid hostname in remote {label} URL: '{cleaned}'.")
    if hostname in LOCAL_HOSTNAMES or hostname.endswith(".local"):
        raise LocalComputeBlockedError(
            f"Blocked local compute URL for {label} ('{cleaned}'). "
            "Localhost, 127.0.0.1, Ollama, and local model server endpoints are prohibited."
        )
    return cleaned


def is_cloud_worker_runtime() -> bool:
    """
    True only when executing inside a recognized remote cloud compute container
    (never on macOS / MacBook developer workstations).
    """
    if sys.platform == "darwin":
        return False

    if any(
        os.getenv(var, "").strip()
        for var in ("K_SERVICE", "CLOUD_RUN_JOB", "CLOUD_BATCH_JOB_ID", "GAE_SERVICE")
    ):
        return True

    role = os.getenv("ENZYSOIL_RUNTIME_ROLE", "").strip().lower()
    return role in ("cloud_worker", "cloud_runner")


def is_local_dev_host() -> bool:
    """True when running as a lightweight local development / UI client."""
    return not is_cloud_worker_runtime()


def get_remote_worker_url() -> Optional[str]:
    """Return validated remote Cloud Run / worker API base URL if configured, else None."""
    raw = (
        os.getenv("ENZYSOIL_REMOTE_WORKER_URL", "").strip()
        or os.getenv("ENZYSOIL_CLOUD_API_URL", "").strip()
    )
    if not raw:
        return None
    return validate_remote_url(raw, label="ENZYSOIL_REMOTE_WORKER_URL")


def get_remote_gpu_worker_url() -> Optional[str]:
    """Return validated remote GPU worker (Cloud Batch / Vertex) endpoint if configured, else None."""
    raw = os.getenv("ENZYSOIL_REMOTE_GPU_WORKER_URL", "").strip()
    if not raw:
        return None
    return validate_remote_url(raw, label="ENZYSOIL_REMOTE_GPU_WORKER_URL")


def block_local_model_runtime(runtime_name: str) -> None:
    """Unconditionally refuse execution of local LLM, GGUF, Metal, CUDA, Ollama, or rule-fallback runtimes."""
    raise LocalComputeBlockedError(
        f"Local model/compute runtime '{runtime_name}' is permanently disabled. "
        "EnzySoil AI operates exclusively through remote cloud AI APIs and cloud workers "
        "with zero cloud-to-local fallback."
    )


def reject_local_model_identifier(model_id: str) -> str:
    """Reject ESLM, Ollama, MLX, llama.cpp, or deterministic local identifiers."""
    clean = (model_id or "").strip()
    lowered = clean.lower()
    if (
        not lowered
        or lowered in DISALLOWED_LOCAL_MODEL_IDS
        or lowered.startswith(("eslm-", "eslm_", "ollama:", "ollama/", "local:", "local/", "mlx-", "gguf:"))
        or lowered.endswith(".gguf")
    ):
        raise LocalComputeBlockedError(
            f"Model identifier '{model_id}' targets disabled local/fallback compute. "
            "Specify a cloud model such as 'gemini-2.5-flash', 'gemini-2.5-pro', 'gpt-4.1-mini', or 'gpt-4o'."
        )
    return clean


def require_cloud_worker(operation: str) -> None:
    """Fail closed if a heavy scientific or compute operation is invoked on local workstation hardware."""
    if not is_cloud_worker_runtime():
        raise LocalComputeBlockedError(
            f"Heavy compute operation '{operation}' is blocked on local hardware ({sys.platform}). "
            "Configure ENZYSOIL_REMOTE_WORKER_URL to dispatch work to Google Cloud Run / Cloud Batch."
        )


def cloud_unavailable_http_exception(operation: str, message: str) -> HTTPException:
    """Build a consistent HTTP 503 response when remote cloud services are unconfigured or unreachable."""
    return HTTPException(
        status_code=503,
        detail={
            "error": "cloud_compute_unavailable",
            "operation": operation,
            "executed_locally": False,
            "local_compute_disabled": True,
            "message": message,
        },
    )


async def forward_to_remote_worker(
    method: str,
    path: str,
    *,
    json_payload: Any = None,
    params: Optional[Dict[str, Any]] = None,
    timeout: float = 120.0,
) -> Dict[str, Any]:
    """Forward an API call to the configured remote Google Cloud worker; never falls back locally."""
    base_url = get_remote_worker_url()
    if not base_url:
        raise CloudServiceUnavailableError(
            "ENZYSOIL_REMOTE_WORKER_URL is not configured; cannot execute workload remotely and local execution is disabled."
        )

    target_url = f"{base_url}{path if path.startswith('/') else '/' + path}"
    headers: Dict[str, str] = {"X-EnzySoil-Client-Mode": "thin_client"}
    worker_token = os.getenv("ENZYSOIL_REMOTE_WORKER_TOKEN", "").strip()
    if worker_token:
        headers["Authorization"] = f"Bearer {worker_token}"

    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            resp = await client.request(
                method=method.upper(),
                url=target_url,
                json=json_payload,
                params=params,
                headers=headers,
            )
    except httpx.RequestError as exc:
        raise CloudServiceUnavailableError(
            f"Remote cloud worker unreachable at '{target_url}': {exc}"
        ) from exc

    if resp.status_code >= 400:
        raise CloudServiceUnavailableError(
            f"Remote cloud worker returned HTTP {resp.status_code} for '{path}': {resp.text[:400]}"
        )

    try:
        data = resp.json()
    except ValueError as exc:
        raise CloudServiceUnavailableError(
            f"Remote cloud worker returned non-JSON payload for '{path}'."
        ) from exc

    if isinstance(data, dict):
        data.setdefault("executed_locally", False)
        data.setdefault("remote_worker_url", base_url)
    return data


async def stream_from_remote_worker(
    path: str,
    *,
    json_payload: Dict[str, Any],
    timeout: float = 180.0,
) -> AsyncGenerator[str, None]:
    """Stream SSE frames from a configured remote Cloud Run worker without local execution."""
    base_url = get_remote_worker_url()
    if not base_url:
        raise CloudServiceUnavailableError(
            "ENZYSOIL_REMOTE_WORKER_URL is not configured for remote AI streaming."
        )

    target_url = f"{base_url}{path if path.startswith('/') else '/' + path}"
    headers: Dict[str, str] = {"Accept": "text/event-stream", "X-EnzySoil-Client-Mode": "thin_client"}
    worker_token = os.getenv("ENZYSOIL_REMOTE_WORKER_TOKEN", "").strip()
    if worker_token:
        headers["Authorization"] = f"Bearer {worker_token}"

    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            async with client.stream("POST", target_url, json=json_payload, headers=headers) as resp:
                if resp.status_code >= 400:
                    body = await resp.aread()
                    raise CloudServiceUnavailableError(
                        f"Remote AI stream error HTTP {resp.status_code}: {body.decode('utf-8', errors='replace')[:300]}"
                    )
                async for chunk in resp.aiter_text():
                    if chunk:
                        yield chunk
    except httpx.RequestError as exc:
        raise CloudServiceUnavailableError(
            f"Remote AI stream connection failed for '{target_url}': {exc}"
        ) from exc


async def guard_or_proxy_endpoint(
    method: str,
    path: str,
    *,
    operation: str,
    json_payload: Any = None,
    params: Optional[Dict[str, Any]] = None,
    timeout: float = 120.0,
) -> Optional[Dict[str, Any]]:
    """
    Use at the start of heavy compute HTTP endpoints:
    - In cloud worker runtime: returns None so the container executes the endpoint.
    - On local workstation / thin client: proxies to remote worker if configured,
      or raises HTTP 503 failing closed with executed_locally=False.
    """
    if is_cloud_worker_runtime():
        return None

    try:
        return await forward_to_remote_worker(
            method,
            path,
            json_payload=json_payload,
            params=params,
            timeout=timeout,
        )
    except LocalComputeBlockedError as exc:
        raise cloud_unavailable_http_exception(operation, str(exc)) from exc
    except CloudServiceUnavailableError as exc:
        raise cloud_unavailable_http_exception(operation, str(exc)) from exc


def get_cloud_posture() -> Dict[str, Any]:
    """Return current cloud-only configuration posture without running OS hardware probes."""
    remote_url: Optional[str] = None
    remote_error: Optional[str] = None
    try:
        remote_url = get_remote_worker_url()
    except (LocalComputeBlockedError, CloudServiceUnavailableError) as exc:
        remote_error = str(exc)

    gpu_url: Optional[str] = None
    try:
        gpu_url = get_remote_gpu_worker_url()
    except (LocalComputeBlockedError, CloudServiceUnavailableError):
        gpu_url = None

    has_openai = bool(os.getenv("OPENAI_API_KEY", "").strip())
    has_gemini = bool(os.getenv("GEMINI_API_KEY", "").strip())
    has_vertex = bool(
        (os.getenv("VERTEX_AI_PROJECT", "").strip() or os.getenv("GOOGLE_CLOUD_PROJECT", "").strip())
    )
    has_anthropic = bool(os.getenv("ANTHROPIC_API_KEY", "").strip())
    cloud_llm_configured = has_openai or has_gemini or has_vertex or has_anthropic

    has_cloud_sql = bool(os.getenv("CLOUD_SQL_DSN", "").strip() or os.getenv("DATABASE_URL", "").strip())
    has_supabase = bool(os.getenv("SUPABASE_URL", "").strip() and os.getenv("SUPABASE_KEY", "").strip())
    has_cloud_tasks = bool(
        (os.getenv("GCP_PROJECT_ID", "").strip() or os.getenv("GOOGLE_CLOUD_PROJECT", "").strip())
        and os.getenv("GCP_CLOUD_TASKS_QUEUE", "").strip()
    )

    is_worker = is_cloud_worker_runtime()
    return {
        "execution_mode": "cloud_worker" if is_worker else "thin_client_cloud_only",
        "is_cloud_worker": is_worker,
        "local_compute_disabled": True,
        "local_model_inference_disabled": True,
        "local_fallback_disabled": True,
        "local_hardware_probing_disabled": True,
        "remote_worker_configured": bool(remote_url),
        "remote_worker_url": remote_url,
        "remote_worker_config_error": remote_error,
        "remote_gpu_worker_configured": bool(gpu_url),
        "cloud_llm_configured": cloud_llm_configured,
        "cloud_llm_providers": {
            "vertex_ai": has_vertex,
            "gemini_api": has_gemini,
            "openai": has_openai,
            "anthropic": has_anthropic,
        },
        "cloud_tasks_configured": has_cloud_tasks,
        "cloud_database_configured": has_cloud_sql or has_supabase,
        "cloud_database_backend": (
            "Cloud SQL PostgreSQL" if has_cloud_sql else ("Supabase PostgreSQL" if has_supabase else "Unconfigured")
        ),
        "gcs_artifacts_bucket": os.getenv("GCS_ARTIFACTS_BUCKET", "").strip() or None,
    }
