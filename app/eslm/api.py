"""
EnzySoil Language Model (ESLM) — Decommissioned Local Runtime Router
===================================================================
Local on-device Apple Metal / GGUF / offline fallback execution is permanently
disabled. Read-only status endpoints honestly report cloud-only posture, while
local model load/inference/training routes return HTTP 410 Gone.
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from ..cloud_guard import get_cloud_posture
from .diagnostics import get_hardware_telemetry
from .manifest import get_model_manifest
from .model_manager import get_model_manager

router = APIRouter(prefix="/api/eslm", tags=["EnzySoil Cloud Posture (ESLM Disabled)"])

_DISABLED_DETAIL = {
    "error": "local_compute_disabled",
    "local_compute_disabled": True,
    "executed_locally": False,
    "message": (
        "Local ESLM (GGUF / Apple Metal / offline fallback) execution is permanently disabled. "
        "Route AI requests through remote Cloud AI endpoints (/api/eaie/chat/stream with Vertex AI / OpenAI)."
    ),
}


@router.get("/model/info")
def get_active_model_info():
    """Returns Cloud-Only status confirming local ESLM is disabled."""
    return get_model_manager().get_active_model_info()


@router.get("/variants")
def list_supported_variants():
    """Lists deprecated ESLM variants with local execution marked blocked."""
    return {
        "local_compute_disabled": True,
        "manifest": get_model_manifest().model_dump(),
        "variants": get_model_manager().list_variants(),
    }


@router.post("/model/load")
def load_model_variant(payload: dict):
    """Permanently disabled: never load local model weights into MacBook RAM."""
    raise HTTPException(status_code=410, detail=_DISABLED_DETAIL)


@router.post("/model/unload")
def unload_model():
    """Confirms local ESLM weights remain disabled."""
    return get_model_manager().unload_model()


@router.get("/diagnostics")
def get_diagnostics():
    """Returns cloud infrastructure posture without local sysctl/vm_stat/Metal probing."""
    return {
        **get_hardware_telemetry(active_variant="cloud_only"),
        "cloud_posture": get_cloud_posture(),
    }


@router.post("/chat/stream")
async def eslm_chat_stream_endpoint(payload: dict):
    """Permanently disabled: local/offline streaming inference is prohibited."""
    raise HTTPException(status_code=410, detail=_DISABLED_DETAIL)


@router.post("/training/prepare")
def prepare_training_dataset(payload: dict = None):
    """Permanently disabled: Apple Silicon LoRA preparation/training is blocked locally."""
    raise HTTPException(status_code=410, detail=_DISABLED_DETAIL)
