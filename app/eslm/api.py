"""
EnzySoil Language Model (ESLM) — FastAPI REST & SSE Streaming Router
Provides API endpoints for model status, live hardware diagnostics,
variant switching, on-device chat streaming, and fine-tuning pipelines.
"""

from __future__ import annotations
import json
import logging
from typing import Dict, Any, Optional
from fastapi import APIRouter, HTTPException, BackgroundTasks
from fastapi.responses import StreamingResponse

from .manifest import get_model_manifest, get_variant_spec
from .diagnostics import get_hardware_telemetry
from .model_manager import get_model_manager
from .runtime.engine import eslm_inference_engine
from .training.dataset_generator import generate_enzysoil_instruction_dataset
from .training.train_lora import run_lora_training

logger = logging.getLogger("enzysoil.eslm.api")

router = APIRouter(prefix="/api/eslm", tags=["EnzySoil Language Model (ESLM)"])

@router.get("/model/info")
def get_active_model_info():
    """Returns active ESLM model information, provenance, and unified memory status."""
    manager = get_model_manager()
    return manager.get_active_model_info()

@router.get("/variants")
def list_supported_variants():
    """Lists all supported ESLM model variants and local installation state."""
    manager = get_model_manager()
    return {
        "manifest": get_model_manifest().model_dump(),
        "variants": manager.list_variants()
    }

@router.post("/model/load")
def load_model_variant(payload: dict):
    """Loads a specific ESLM model variant into memory."""
    variant_id = payload.get("variant_id")
    if not variant_id:
        raise HTTPException(status_code=400, detail="variant_id is required")
    manager = get_model_manager()
    try:
        return manager.load_model(variant_id)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))

@router.post("/model/unload")
def unload_model():
    """Unloads the active model from memory to free unified RAM."""
    manager = get_model_manager()
    return manager.unload_model()

@router.get("/diagnostics")
def get_diagnostics():
    """Returns real-time Apple Silicon M3 hardware and inference telemetry."""
    manager = get_model_manager()
    return get_hardware_telemetry(active_variant=manager.active_variant)

@router.post("/chat/stream")
async def eslm_chat_stream_endpoint(payload: dict):
    """
    Direct token-by-token SSE streaming endpoint for ESLM.
    Zero commercial hosted LLM APIs: runs 100% locally on Apple Silicon Metal or in-process.
    """
    messages = payload.get("messages", [])
    prompt = payload.get("message", "")
    if prompt and not messages:
        messages = [{"role": "user", "content": prompt}]

    if not messages:
        raise HTTPException(status_code=400, detail="messages or message is required")

    manager = get_model_manager()
    variant = payload.get("variant", manager.active_variant)
    temperature = float(payload.get("temperature", 0.2))
    system_prompt = payload.get(
        "system_prompt",
        "You are EnzySoil Language Model (ESLM), an independent on-device scientific AI assistant. "
        "Strictly adhere to the Zero Fabrication Policy and ground all statements in verified biochemistry."
    )

    async def event_generator():
        yield f"event: model_info\ndata: {json.dumps({'variant': variant, 'platform': 'Apple Silicon Metal (100% Local)'})}\n\n"
        async for chunk in eslm_inference_engine.stream_chat(
            messages=messages,
            system_prompt=system_prompt,
            variant_id=variant,
            temperature=temperature
        ):
            yield f"event: text_delta\ndata: {json.dumps({'delta': chunk})}\n\n"
        yield f"event: message_complete\ndata: {json.dumps({'status': 'completed', 'variant': variant})}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no"
        }
    )

@router.post("/training/prepare")
def prepare_training_dataset(payload: dict = None):
    """Prepares and validates domain instruction dataset for Apple Silicon LoRA fine-tuning."""
    payload = payload or {}
    limit = payload.get("limit")
    try:
        res = generate_enzysoil_instruction_dataset(limit=limit)
        plan = run_lora_training(dry_run=True)
        return {"dataset": res, "training_plan": plan}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))
